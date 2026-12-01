from contextlib import closing
import sqlite3
from zipfile import ZipFile

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from desktop.runner import DesktopSession, restore_backup


def test_readiness_checks_build_and_pins_library(tmp_path, monkeypatch):
    from backend.app import main
    from backend.app.core.data_manager import ensure_library_id

    assets = tmp_path / "assets"
    assets.mkdir()
    entry = assets / "index-test.js"
    entry.write_text("export {};", encoding="ascii")
    (tmp_path / "index.html").write_text(
        '<script type="module" src="/assets/index-test.js"></script>', encoding="ascii"
    )
    monkeypatch.setattr(main, "_frontend_dist", tmp_path)

    with TestClient(main.app, base_url="http://127.0.0.1:8000") as client:
        response = client.get("/api/ready")
        assert response.status_code == 200
        body = response.json()
        assert body["protocol"] == 1
        assert body["library_id"] == ensure_library_id()
        assert len(body["frontend_build"]) == 64
        assert client.get("/api/health", headers={"X-Study-Library": body["library_id"]}).status_code == 200
        assert client.get("/api/health", headers={"X-Study-Library": "0" * 32}).status_code == 409
        entry.unlink()
        response = client.get("/api/ready")
        assert response.status_code == 503
        assert response.json()["reason"] == "frontend"


def test_spa_fallback_only_applies_to_page_routes(tmp_path):
    from backend.app.main import SPAStaticFiles

    (tmp_path / "index.html").write_text("<main>App</main>", encoding="ascii")
    app = FastAPI()
    app.mount("/", SPAStaticFiles(directory=tmp_path, html=True))
    with TestClient(app) as client:
        page = client.get("/reader/6?page=21")
        assert page.status_code == 200
        assert page.headers["cache-control"] == "no-cache"
        assert "App" in page.text
        for missing in ("/assets/removed.js", "/assets/no-extension", "/favicon.ico", "/api/unknown"):
            assert client.get(missing).status_code == 404


def _backup(tmp_path, extra_member=None):
    db_path = tmp_path / "original.db"
    with closing(sqlite3.connect(db_path)) as db:
        db.execute("CREATE TABLE books (id integer, title text)")
        db.execute("INSERT INTO books VALUES (1, 'Test PDF')")
        db.commit()
    archive_path = tmp_path / "backup.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.write(db_path, "study.db")
        archive.writestr("uploads/示例.pdf", b"%PDF")
        archive.writestr(".secret_key", b"fixture")
        archive.writestr("runtime/server.url", b"http://127.0.0.1:8000")
        if extra_member is not None:
            archive.writestr(extra_member, b"invalid")
    return archive_path


def test_desktop_restores_verified_backup_into_a_new_library(tmp_path):
    archive = _backup(tmp_path)
    library = tmp_path / "data"
    restore_backup(archive, library)
    with closing(sqlite3.connect(library / "study.db")) as db:
        assert db.execute("SELECT title FROM books").fetchone() == ("Test PDF",)
    assert (library / "uploads" / "示例.pdf").read_bytes() == b"%PDF"
    assert (library / ".secret_key").read_bytes() == b"fixture"
    assert not (library / "runtime").exists()
    with pytest.raises(ValueError, match="数据目录已存在"):
        restore_backup(archive, library)


@pytest.mark.parametrize("member", ["../data", "C:/study.db", "uploads/CON.txt", "UPLOADS/示例.PDF"])
def test_invalid_restore_never_publishes_a_partial_library(tmp_path, member):
    library = tmp_path / "data"
    with pytest.raises(ValueError, match="不安全或重复"):
        restore_backup(_backup(tmp_path, member), library)
    assert not library.exists()


def test_desktop_session_requires_the_paired_browser_and_trusted_origin():
    app = FastAPI()

    @app.get("/")
    def index():
        return {"ready": True}

    token = "a" * 64
    url = "http://127.0.0.1:45678"
    with TestClient(DesktopSession(app, 45678, token), base_url=url) as client:
        assert client.get("/").status_code == 403
        assert client.get("/_desktop/session/wrong").status_code == 403
        bootstrap = client.get(f"/_desktop/session/{token}", follow_redirects=False)
        assert bootstrap.status_code == 303
        assert bootstrap.headers["location"] == "/"
        assert "HttpOnly" in bootstrap.headers["set-cookie"]
        assert client.get("/").json() == {"ready": True}
        assert client.get("/", headers={"Origin": "https://example.com"}).status_code == 403
        assert client.get("/", headers={"Host": "localhost:45678"}).status_code == 403
