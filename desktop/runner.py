"""Launch the packaged Study Assistant backend from its desktop window."""

from __future__ import annotations

import asyncio
from contextlib import closing
import hmac
import json
import ntpath
import os
from pathlib import Path, PureWindowsPath
import secrets
import shutil
import socket
import sqlite3
import stat
import sys
import tempfile
import threading
from zipfile import ZipFile


def is_reserved_windows_name(name: str) -> bool:
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(name)
    return PureWindowsPath(name).is_reserved()


def restore_backup(archive: Path, destination: Path) -> None:
    """Restore the ZIP created by scripts/maintenance/backup.py on first launch."""
    if destination.exists():
        raise ValueError("桌面版数据目录已存在，无法导入备份。")
    with tempfile.TemporaryDirectory(prefix="restore-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "data"
        stage.mkdir()
        with ZipFile(archive) as backup:
            seen = set()
            entries = []
            for member in backup.infolist():
                parts = member.filename.removesuffix("/").split("/")
                normalized = "/".join(parts).casefold()
                if (
                    normalized in seen
                    or stat.S_ISLNK(member.external_attr >> 16)
                    or any(
                        part in {"", ".", ".."}
                        or part.endswith((" ", "."))
                        or any(char in '<>:"\\|?*' or ord(char) < 32 for char in part)
                        or is_reserved_windows_name(part)
                        for part in parts
                    )
                ):
                    raise ValueError("备份含有不安全或重复的文件路径。")
                seen.add(normalized)
                if any(part.casefold() == ".env" or part.casefold().startswith(".env.") for part in parts):
                    continue
                if parts[0].casefold() in {"runtime", "study.db-wal", "study.db-shm", "study.db-journal"}:
                    continue
                entries.append((member, stage.joinpath(*parts)))

            if "study.db" not in seen:
                raise ValueError("备份 ZIP 缺少 study.db，请选择学习助手生成的备份。")
            for member, target in entries:
                if member.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with backup.open(member) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)

        with closing(sqlite3.connect((stage / "study.db").as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("备份数据库未通过完整性检查。")
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='books'").fetchone() is None:
                raise ValueError("该数据库不是可导入的学习助手资料库。")
        stage.rename(destination)


class DesktopSession:
    """Grant only the paired desktop window access to the loopback server."""

    def __init__(self, app, port: int, token: str):
        self.app = app
        self.host = f"127.0.0.1:{port}"
        self.token = token
        self.cookie = f"study_desktop_{port}"

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        from starlette.requests import Request
        from starlette.responses import PlainTextResponse, RedirectResponse

        request = Request(scope)
        if request.headers.get("host") != self.host:
            response = PlainTextResponse("Forbidden", status_code=403)
        elif request.method == "GET" and hmac.compare_digest(
            scope["path"].encode("utf-8"), ("/_desktop/session/" + self.token).encode("utf-8")
        ):
            response = RedirectResponse("/", status_code=303, headers={"Referrer-Policy": "no-referrer"})
            response.set_cookie(self.cookie, self.token, httponly=True, samesite="strict")
        elif hmac.compare_digest(
            request.cookies.get(self.cookie, "").encode("utf-8"), self.token.encode("utf-8")
        ) and request.headers.get("origin", "http://" + self.host) == "http://" + self.host:
            return await self.app(scope, receive, send)
        else:
            response = PlainTextResponse("请通过学习助手桌面窗口访问。", status_code=403)
        await response(scope, receive, send)


async def serve(listener: socket.socket, home: Path, port: int) -> None:
    import uvicorn
    from backend.app.main import app

    token = secrets.token_hex(32)
    server = uvicorn.Server(uvicorn.Config(
        DesktopSession(app, port, token),
        host="127.0.0.1",
        port=port,
        access_log=False,
        proxy_headers=False,
        ws="none",
        timeout_graceful_shutdown=5,
    ))
    loop = asyncio.get_running_loop()

    def wait_for_window() -> None:
        # Closing the desktop app or losing its process closes the pipe.
        sys.stdin.buffer.read(1)
        if not loop.is_closed():
            loop.call_soon_threadsafe(setattr, server, "should_exit", True)

    threading.Thread(target=wait_for_window, daemon=True).start()
    task = asyncio.create_task(server.serve(sockets=[listener]))
    while not task.done() and not server.started:
        await asyncio.sleep(0.05)
    if server.started and not server.should_exit:
        port_file = home / "port"
        port_file.write_text(str(port), encoding="ascii")
        temporary = home / "ready.tmp"
        temporary.write_text(json.dumps({"pid": os.getpid(), "port": port, "token": token}), encoding="utf-8")
        temporary.replace(home / "ready.json")
    await task


def main() -> None:
    home = Path(sys.argv[1]).resolve()
    data = home / "data"
    if len(sys.argv) > 2:
        restore_backup(Path(sys.argv[2]), data)
    os.environ["DATA_DIR"] = str(data)
    # Jieba and other components may use the working directory for caches.
    os.chdir(home)
    # Initialize the Windows native PDFText dependency on the main thread.
    # Its first import can block indefinitely from a background task.
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    import numpy  # noqa: F401

    port_file = home / "port"
    try:
        port = int(port_file.read_text(encoding="ascii"))
        if not 1 <= port <= 65535:
            port = 0
    except (FileNotFoundError, ValueError):
        port = 0
    with socket.socket() as listener:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            listener.bind(("127.0.0.1", port))
        except OSError:
            if port == 0:
                raise
            listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        os.environ["PORT"] = str(port)
        asyncio.run(serve(listener, home, port))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, sqlite3.DatabaseError, ValueError) as exc:
        print(f"[desktop] {exc}", file=sys.stderr, flush=True)
        raise SystemExit(1) from exc
