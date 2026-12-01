from __future__ import annotations

import hashlib
import io
import json
from urllib.parse import quote
from zipfile import ZipFile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, insert
from sqlalchemy.orm import Session

from backend.app.api import shelves
from backend.app.core.config import settings
from backend.app.core.database import Base, get_db
from backend.app.models import Annotation, Book, Chapter, EvidenceCard, KnowledgeNote, Note, Shelf, shelf_books


@pytest.fixture
def export_client(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(settings, "uploads_dir", uploads)
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    engine = create_engine(f"sqlite:///{tmp_path / 'shelves.sqlite'}")
    Base.metadata.create_all(engine)

    def test_db():
        with Session(engine) as session:
            yield session

    app = FastAPI()
    app.include_router(shelves.router)
    app.dependency_overrides[get_db] = test_db
    with TestClient(app) as client:
        yield client, engine, uploads
    engine.dispose()


def test_export_includes_direct_members_with_originals_notes_and_source_locations(export_client):
    client, engine, uploads = export_client
    original = b"%PDF-1.7\noriginal study text"
    (uploads / "owned.pdf").write_bytes(original)
    (uploads / "slides.pptx").write_bytes(b"original slide bytes")
    (uploads / "child.pdf").write_bytes(b"child-only bytes")
    (uploads.parent / "outside.pdf").write_bytes(b"outside-root bytes")

    with Session(engine) as db:
        shelf = Shelf(name="近代史 / 研究\r\n", description="课程归档")
        db.add(shelf)
        db.flush()
        child = Shelf(name="子书架", parent_id=shelf.id)
        owned = Book(title='同名 #<script>"', file_path="owned.pdf", file_type="pdf", total_pages=10,
                     file_hash=hashlib.sha256(original).hexdigest())
        slides = Book(title=owned.title, file_path="slides.pptx", file_type="pptx", total_pages=5)
        outside = Book(title="原件不可读", file_path="../outside.pdf", file_type="pdf")
        child_book = Book(title="仅属子书架", file_path="child.pdf", file_type="pdf", total_pages=8)
        db.add_all([child, owned, slides, outside, child_book])
        db.flush()
        book_ids = [slides.id, owned.id, outside.id]
        db.execute(insert(shelf_books), [
            {"shelf_id": shelf.id, "book_id": bid, "order_index": index} for index, bid in enumerate(book_ids)
        ] + [{"shelf_id": child.id, "book_id": child_book.id, "order_index": 0}])
        chapter = Chapter(book_id=owned.id, title="章节二", start_page=2)
        db.add(chapter)
        db.flush()
        saved_refs = [{"ref": f"B{owned.id}:CH{chapter.id}:P4-5:C21", "content_hash": "kept-hash"},
                      f"[B{child_book.id}:C20:P6]"]
        db.add_all([
            Note(book_id=owned.id, chapter_id=chapter.id, page=2, content="早期笔记", highlight_json="legacy"),
            KnowledgeNote(book_id=owned.id, chapter_id=chapter.id, title="课程笔记", content="<script>alert(1)</script>",
                          source_refs_json=json.dumps(saved_refs)),
            Annotation(book_id=owned.id, page=3, rect_json='[{"x":0.2,"y":0.3,"w":0.4,"h":0.1}]', note="页内批注",
                       anchor_json='{"segments":[{"page":3}]}', text="所选原文"),
            EvidenceCard(book_id=slides.id, page=4, title="证据卡", evidence_text="幻灯片摘句",
                         source_ref_json=json.dumps({"refs": [f"B{owned.id}:C21:P4-5"]})),
            Note(book_id=outside.id, page=1, content="原文件缺失时保留本条笔记"),
            Note(book_id=child_book.id, page=2, content="仅子书架的笔记"),
        ])
        shelf_id = shelf.id
        db.commit()

    response = client.get(f"/api/shelves/{shelf_id}/export")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["content-length"] == str(len(response.content))
    assert response.headers["cache-control"] == "no-store"
    assert "filename*=UTF-8''" in response.headers["content-disposition"]
    assert quote("近代史") in response.headers["content-disposition"]
    assert sorted(p.name for p in uploads.parent.iterdir() if not p.name.endswith((".sqlite", "-wal", "-shm"))) == [
        "outside.pdf", "uploads",
    ]

    with ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read("manifest.json"))
        index = archive.read("index.html").decode()
        assert manifest["format_version"] == 1
        assert manifest["shelf"]["name"] == "近代史 / 研究\r\n"
        assert [book["id"] for book in manifest["books"]] == book_ids
        pptx, pdf, missing = manifest["books"]
        assert archive.read(pdf["original"]) == original
        assert archive.read(pptx["original"]) == b"original slide bytes"
        assert pdf["file_hash"] == hashlib.sha256(original).hexdigest()
        assert set(archive.namelist()) == {pdf["original"], pptx["original"], "index.html", "manifest.json"}
        assert all(name.count("/") <= 1 for name in archive.namelist())
        assert missing["original_status"] == "missing" and missing["original"] is None
        legacy, note, annotation = pdf["records"]
        assert legacy["highlight"] == "legacy"
        assert note["chapter_title"] == "章节二" and note["chapter_start_page"] == 2
        assert note["source_refs"] == saved_refs
        assert annotation["anchor"] == {"segments": [{"page": 3}]}
        assert annotation["rect"][0]["x"] == 0.2
        assert '"#page' not in index
        assert f'{quote(pdf["original"])}#page=4' in index
        assert f'{quote(pdf["original"])}#page=3' in index
        assert f'{quote(pptx["original"])}#page' not in index
        assert "书架外引用" in index and "仅子书架的笔记" not in index
        assert "原文件缺失时保留本条笔记" in index
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in index and "<script>" not in index
        assert "outside-root bytes" not in response.content.decode(errors="ignore")


def test_export_marks_changed_original_and_handles_empty_or_deleted_shelves(export_client):
    client, engine, uploads = export_client
    (uploads / "changed.pdf").write_bytes(b"replaced document")
    with Session(engine) as db:
        shelf, empty = Shelf(name="Changed file"), Shelf(name="Empty")
        book = Book(title="Doc", file_path="changed.pdf", file_type="pdf", file_hash="a" * 64, total_pages=10)
        db.add_all([shelf, empty, book])
        db.flush()
        db.execute(insert(shelf_books).values(shelf_id=shelf.id, book_id=book.id, order_index=0))
        db.add(Note(book_id=book.id, page=2, content="旧版第 2 页的笔记"))
        shelf_id, empty_id = shelf.id, empty.id
        db.commit()

    response = client.get(f"/api/shelves/{shelf_id}/export")
    with ZipFile(io.BytesIO(response.content)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        book = manifest["books"][0]
        assert book["original_status"] == "changed"
        assert archive.read(book["original"]) == b"replaced document"
        index = archive.read("index.html").decode()
        assert "请核对引用页码" in index and "#page=" not in index

    response = client.get(f"/api/shelves/{empty_id}/export")
    with ZipFile(io.BytesIO(response.content)) as archive:
        assert set(archive.namelist()) == {"index.html", "manifest.json"}
        assert json.loads(archive.read("manifest.json"))["books"] == []
    assert client.get("/api/shelves/999999/export").status_code == 404
