"""Build a portable snapshot of one shelf and its reading records."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from typing import BinaryIO
from urllib.parse import quote
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import resolve_under, settings
from backend.app.models import Annotation, Book, Chapter, EvidenceCard, KnowledgeNote, Note, Shelf, shelf_books


_RECORD_FIELDS = (
    (Note, "legacy_note", ("chapter_id", "content", "highlight_json")),
    (KnowledgeNote, "note", ("chapter_id", "title", "content", "origin", "tags_json", "source_refs_json",
                             "source_annotation_id")),
    (Annotation, "annotation", ("text", "note", "origin", "color", "mark_type", "rect_json", "anchor_json",
                                "schema_version", "status")),
    (EvidenceCard, "evidence", ("chapter_id", "title", "evidence_text", "claim_text", "origin", "tags_json",
                                "source_ref_json", "verification_status")),
)
_RECORD_LABELS = {"legacy_note": "阅读笔记", "note": "知识笔记", "annotation": "批注", "evidence": "证据卡"}
_FILE_STATUS = {"missing": "原文件缺失或不可读取", "changed": "原文件与入库时的指纹不同，请核对引用页码"}
_REFERENCE = re.compile(r"\[?B([0-9]{1,18})(?::(?:CH|C)[0-9]+)?(?::P([0-9]{1,9})(?:-[0-9]+)?)?(?::C[0-9]+)?\]?")


def safe_export_name(value: str) -> str:
    """Return a single portable filename component with a bounded UTF-8 length."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "_", value).strip(" .")
    return cleaned.encode("utf-8")[:150].decode("utf-8", errors="ignore").rstrip(" .") or "未命名"


def _decode_record_field(value: str | None):
    if not value:
        return None
    try:
        return json.loads(value)
    except ValueError:
        return value  # Preserve a legacy value even when it cannot be parsed as JSON.


def _capture_shelf(db: Session, shelf_id: int) -> tuple[dict | None, dict[int, str]]:
    # sqlite3's legacy transaction mode needs an explicit BEGIN for a stable read snapshot.
    db.connection().exec_driver_sql("BEGIN")
    try:
        shelf = db.get(Shelf, shelf_id)
        if shelf is None:
            return None, {}
        members = select(shelf_books.c.book_id).where(shelf_books.c.shelf_id == shelf_id)
        rows = db.scalars(select(Book).join(shelf_books, shelf_books.c.book_id == Book.id)
                          .where(shelf_books.c.shelf_id == shelf_id)
                          .order_by(shelf_books.c.order_index, Book.id)).all()
        books = {row.id: {"id": row.id, "title": row.title, "file_type": row.file_type,
                          "page_count": row.total_pages, "expected_file_hash": row.file_hash,
                          "original": None, "records": []} for row in rows}
        paths = {row.id: row.file_path for row in rows}
        chapters = {row.id: row for row in db.scalars(select(Chapter).where(Chapter.book_id.in_(members)))}

        for model, kind, fields in _RECORD_FIELDS:
            for row in db.scalars(select(model).where(model.book_id.in_(members)).order_by(model.id)):
                record = {"id": row.id, "type": kind, "page": row.page, "created_at": row.created_at.isoformat()}
                for field in fields:
                    value = getattr(row, field)
                    if field.endswith("_json"):
                        record[field.removesuffix("_json")] = _decode_record_field(value)
                    else:
                        record[field] = value
                chapter = chapters.get(record.get("chapter_id"))
                if chapter and chapter.book_id == row.book_id:
                    record["chapter_title"] = chapter.title
                    record["chapter_start_page"] = chapter.start_page
                books[row.book_id]["records"].append(record)

        return {"format_version": 1, "exported_at": datetime.now(timezone.utc).isoformat(),
                "shelf": {"id": shelf.id, "name": shelf.name, "description": shelf.description},
                "books": list(books.values())}, paths
    finally:
        db.rollback()  # Release the read snapshot before copying potentially large files.


def _copy_original(archive: ZipFile, book: dict, relative_path: str) -> None:
    source = resolve_under(settings.uploads_dir, relative_path)
    if source is None or not source.is_file():
        book["original_status"] = "missing"
        return
    suffix = book["file_type"] if book["file_type"] in {"pdf", "docx", "pptx"} else "bin"
    archive_name = f'originals/{book["id"]}-{safe_export_name(book["title"])}.{suffix}'
    try:
        original = source.open("rb")
    except (FileNotFoundError, PermissionError):
        book["original_status"] = "missing"
        return
    digest = hashlib.sha256()
    with original, archive.open(archive_name, "w", force_zip64=True) as target:
        for block in iter(lambda: original.read(1024 * 1024), b""):
            target.write(block)
            digest.update(block)
    book["original"] = archive_name
    book["file_hash"] = digest.hexdigest()
    expected = book["expected_file_hash"]
    book["original_status"] = "changed" if expected and expected.lower() != book["file_hash"] else "included"


def _original_link(book: dict, page: int | None = None) -> str:
    if not book["original"]:
        return ""
    path = quote(book["original"])
    if (book["original_status"] == "included" and book["file_type"] == "pdf" and page and page > 0
            and (not book["page_count"] or page <= book["page_count"])):
        return f'<a href="{path}#page={page}">打开原文第 {page} 页</a>'
    return f'<a href="{path}">打开原文件</a>'


def _render_reference(ref, books: dict[int, dict]) -> str:
    value = ref.get("ref") if isinstance(ref, dict) else ref
    saved = escape(value if isinstance(value, str) else json.dumps(ref, ensure_ascii=False))
    match = _REFERENCE.fullmatch(value.strip()) if isinstance(value, str) else None
    if not match:
        return f'<li><code>{saved}</code></li>'
    book_id, page = match.groups()
    book = books.get(int(book_id))
    if book is None:
        return f'<li><code>{saved}</code> · 书架外引用</li>'
    link = _original_link(book, int(page) if page else None)
    return f'<li><code>{saved}</code> · {escape(book["title"])} {link}</li>'


def _render_record(record: dict, book: dict, books: dict[int, dict]) -> str:
    label = _RECORD_LABELS[record["type"]]
    title = f'{label} · {escape(record["title"])}' if record.get("title") else label
    page = record["page"]
    location = [escape(record["chapter_title"])] if record.get("chapter_title") else []
    if page and page > 0:
        location.append(f"第 {page} 页")
    elif record.get("chapter_start_page"):
        page = record["chapter_start_page"]
        location.append(f"章节起始第 {page} 页")
    if record.get("status") == "needs_reanchor":
        location.append("标注位置需复核")
        page = None
    link = _original_link(book, page)
    if link:
        location.append(link)
    paragraphs = "".join(f'<p class="text">{escape(record[key])}</p>' for key in (
        "text", "note", "content", "evidence_text", "claim_text",
    ) if record.get(key))
    refs = record.get("source_refs")
    if isinstance(record.get("source_ref"), dict):
        refs = record["source_ref"].get("refs")
    if refs:
        paragraphs += '<p>保存的引用位置</p><ul>' + "".join(
            _render_reference(ref, books) for ref in (refs if isinstance(refs, list) else [refs])
        ) + '</ul>'
    return f'<article><h3>{title}</h3><p class="location">{" · ".join(location)}</p>{paragraphs}</article>'


def _render_index(manifest: dict) -> str:
    title = escape(manifest["shelf"]["name"])
    books = {book["id"]: book for book in manifest["books"]}
    sections = []
    for book in books.values():
        badge = _FILE_STATUS.get(book["original_status"], "")
        records = "".join(_render_record(record, book, books) for record in book["records"])
        sections.append(f'<section><h2>{escape(book["title"])}</h2><p>{_original_link(book)} '
                        f'{badge}</p>{records or "<p>暂无阅读记录。</p>"}</section>')
    return f'''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · 书架资料包</title>
<style>
body {{ max-width: 52rem; margin: 2rem auto; padding: 0 1.1rem; font: 16px/1.6 system-ui, sans-serif; color: #222; }}
section {{ margin: 2rem 0; padding-top: .8rem; border-top: 1px solid #aaa; }}
article {{ margin: 1rem 0; padding-left: 1rem; border-left: 3px solid #bbb; }}
.text {{ white-space: pre-wrap; overflow-wrap: anywhere; }} .location {{ color: #565656; }}
</style>
<h1>{title}</h1><p>{len(books)} 份文献</p>
<p>PDF 页码按文件内页序显示。笔记和证据卡中的引用位置来自保存的记录。</p>
<p><a href="manifest.json">结构化清单</a></p>
{"".join(sections) or "<p>此书架暂无文献。</p>"}
</html>'''


def write_shelf_export(db: Session, shelf_id: int, destination: BinaryIO) -> str | None:
    manifest, paths = _capture_shelf(db, shelf_id)
    if manifest is None:
        return None
    # PDF and OOXML already use compression. Store them as-is and compress the text entries.
    with ZipFile(destination, "w", compression=ZIP_STORED) as archive:
        for book in manifest["books"]:
            _copy_original(archive, book, paths[book["id"]])
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2), compress_type=ZIP_DEFLATED)
        archive.writestr("index.html", _render_index(manifest), compress_type=ZIP_DEFLATED)
    return f'{safe_export_name(manifest["shelf"]["name"])}-书架-{shelf_id}.zip'
