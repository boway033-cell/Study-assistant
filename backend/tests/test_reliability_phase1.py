"""第一阶段可靠性回归测试。"""
from __future__ import annotations

import sqlite3
import asyncio
import io
import tracemalloc
from pathlib import Path
from types import SimpleNamespace

import pytest


def test_upload_streaming_has_bounded_memory():
    from starlette.datastructures import UploadFile
    from backend.app.api.books import _store_validated_upload

    payload = b"%PDF-1.7\n" + (b"x" * (3 * 1024 * 1024))
    upload = UploadFile(io.BytesIO(payload), filename="bounded-memory.pdf")
    tracemalloc.start()
    path, digest, size = asyncio.run(_store_validated_upload(upload, "pdf"))
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    try:
        assert size == len(payload)
        assert len(digest) == 64
        assert peak < 4 * 1024 * 1024
    finally:
        path.unlink(missing_ok=True)


def test_fts_version_round_trip():
    from backend.app.core.data_manager import (
        FTS_INDEX_VERSION,
        get_fts_index_version,
        set_fts_index_version,
    )

    set_fts_index_version(17)
    assert get_fts_index_version() == 17
    set_fts_index_version(FTS_INDEX_VERSION)


def test_global_task_center_reads_persisted_tasks():
    from fastapi.testclient import TestClient
    from backend.app.api.books import delete_book
    from backend.app.core.database import SessionLocal
    from backend.app.main import app
    from backend.app.models import Book, ImportTask

    db = SessionLocal()
    try:
        book = Book(title="Task center", file_path="missing.pdf", file_type="pdf", status="pending")
        db.add(book)
        db.flush()
        db.add(ImportTask(
            id="deep-task-center", book_id=book.id, name="deep", status="running",
            progress=0.42, stage="deep", message="正在分析",
        ))
        db.commit()
        book_id = book.id
        client = TestClient(app, base_url="http://127.0.0.1:8000")
        response = client.get("/api/tasks", params={"active_only": True})
        client.close()
        assert response.status_code == 200
        item = next(item for item in response.json()["items"] if item["task_id"] == "deep-task-center")
        assert item["book_title"] == "Task center"
        assert item["progress"] == 0.42
        delete_book(book_id, db)
    finally:
        db.close()


def test_persisted_task_can_be_cancelled():
    from fastapi.testclient import TestClient
    from backend.app.core.database import SessionLocal
    from backend.app.main import app
    from backend.app.models import Book, ImportTask

    db = SessionLocal()
    try:
        book = Book(title="Cancellable OCR", file_path="missing.pdf", file_type="pdf", status="pending")
        db.add(book)
        db.flush()
        db.add(ImportTask(id="import-cancellable", book_id=book.id, name="import", status="pending", stage="ocr"))
        db.commit()
        client = TestClient(app, base_url="http://127.0.0.1:8000")
        response = client.post("/api/tasks/import-cancellable/cancel")
        client.close()
        assert response.status_code == 200
        assert response.json()["status"] == "cancelled"
        db.expire_all()
        assert db.get(ImportTask, "import-cancellable").status == "cancelled"
    finally:
        db.close()


def test_failed_import_task_can_be_explicitly_retried(monkeypatch):
    from fastapi import HTTPException
    from backend.app.api.books import retry_task_status
    from backend.app.core.database import SessionLocal
    from backend.app.models import Book, ImportTask
    from backend.app.worker import tasks

    db = SessionLocal()
    book = Book(title="Retry import", file_path="missing.pdf", file_type="pdf", status="failed",
                error_msg="temporary failure")
    db.add(book); db.flush()
    original = ImportTask(id="import-explicit-retry", book_id=book.id, name="import", status="failed")
    db.add(original); db.commit(); book_id = book.id
    queued = []
    monkeypatch.setattr(tasks, "_task_registry", {})
    monkeypatch.setattr(tasks, "_ensure_backend", lambda: None)
    monkeypatch.setattr(tasks, "_queue_for", lambda name: SimpleNamespace(put=queued.append))
    monkeypatch.setattr(tasks, "_loop_for", lambda name: None)
    monkeypatch.setattr(tasks.asyncio, "run_coroutine_threadsafe", lambda coro, loop: None)
    try:
        result = tasks.retry_task(original.id)
        db.expire_all()
        assert queued == [result]
        assert db.get(ImportTask, result.id).status == "pending"
        with pytest.raises(HTTPException) as duplicate:
            retry_task_status(original.id)
        assert duplicate.value.status_code == 409
        assert queued == [result]
        tasks.cancel_task(result.id)
        db.expire_all()
        assert db.get(ImportTask, result.id).status == "cancelled"
        assert db.get(Book, book_id).status == "failed"
        assert db.get(Book, book_id).error_msg == "temporary failure"
    finally:
        db.query(ImportTask).filter(ImportTask.book_id == book_id).delete(synchronize_session=False)
        db.commit()
        db.query(Book).filter(Book.id == book_id).delete(synchronize_session=False)
        db.commit(); db.close()


def test_task_lookup_by_id_includes_tasks_outside_recent_list():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.app.api.books import router
    from backend.app.core.database import SessionLocal
    from backend.app.models import Book, ImportTask

    app = FastAPI()
    app.include_router(router)
    with SessionLocal() as db, TestClient(app) as client:
        book = Book(title="Batch lookup", file_path="batch.pdf", file_type="pdf", status="ready")
        db.add(book)
        db.flush()
        book_id = book.id
        tracked = [f"test-live-task-{index:02}" for index in range(34)]
        db.add_all(ImportTask(id=task_id, book_id=book_id, name="reimport", status="pending")
                   for task_id in tracked)
        db.add(ImportTask(id="test-hidden-finished", book_id=book_id, name="reimport", status="done"))
        db.commit()
        try:
            recent = client.get("/api/tasks").json()
            assert recent["active_count"] >= len(tracked)
            assert len(recent["items"]) == 30
            assert all(row["task_id"] != "test-hidden-finished" for row in recent["items"])
            response = client.get("/api/tasks", params={"task_ids": [*tracked, "test-hidden-finished"]})
            assert response.status_code == 200
            payload = response.json()
            assert payload["active_count"] == len(tracked)
            assert {row["task_id"] for row in payload["items"]} == {*tracked, "test-hidden-finished"}
            assert payload["items"][0]["created_at"].endswith(("Z", "+00:00"))
        finally:
            db.query(ImportTask).filter_by(book_id=book_id).delete()
            db.query(Book).filter_by(id=book_id).delete()
            db.commit()


def test_sqlite_online_backup_includes_wal_commits(tmp_path: Path):
    from backend.app.core.data_manager import _sqlite_backup

    source = tmp_path / "source.db"
    backup = tmp_path / "backup.db"
    conn = sqlite3.connect(source)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE sample(value TEXT)")
    conn.execute("INSERT INTO sample VALUES ('committed-in-wal')")
    conn.commit()

    _sqlite_backup(source, backup)
    with sqlite3.connect(backup) as restored:
        assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert restored.execute("SELECT value FROM sample").fetchone()[0] == "committed-in-wal"
    conn.close()


def test_fts_rebuild_crosses_small_batches(monkeypatch):
    from sqlalchemy import text
    from backend.app.api.books import delete_book
    from backend.app.core.database import SessionLocal, engine
    from backend.app.models import Book, Chunk
    from backend.app.services.rag import fts

    db = SessionLocal()
    try:
        book = Book(title="FTS batches", file_path="missing.pdf", file_type="pdf", status="ready")
        db.add(book)
        db.flush()
        db.add_all([
            Chunk(book_id=book.id, content=f"batch content {index}", chunk_index=index)
            for index in range(3)
        ])
        db.commit()
        book_id = book.id
        monkeypatch.setattr(fts, "REBUILD_BATCH_SIZE", 2)

        fts.init_fts(force_rebuild=True)
        with engine.connect() as conn:
            count = conn.execute(
                text("SELECT COUNT(*) FROM fts_books WHERE book_id=:book_id"),
                {"book_id": book_id},
            ).scalar_one()
        assert count == 3
        delete_book(book_id, db)
    finally:
        db.close()


def test_delete_book_cleans_foreign_keys_and_keeps_access_audit():
    from backend.app.api.books import delete_book
    from backend.app.core.database import SessionLocal
    from backend.app.models import (
        Annotation,
        Attempt,
        Book,
        Chapter,
        Chunk,
        ImportTask,
        KnowledgeNode,
        LiteratureAccessAttempt,
        Note,
        Quiz,
    )

    db = SessionLocal()
    try:
        book = Book(title="Delete lifecycle", file_path="missing.pdf", file_type="pdf", status="ready")
        other = Book(title="Cross reference", file_path="other.pdf", file_type="pdf", status="ready")
        db.add_all([book, other])
        db.flush()
        chapter = Chapter(book_id=book.id, title="One", level=1, order_index=0)
        db.add(chapter)
        db.flush()
        chunk = Chunk(book_id=book.id, chapter_id=chapter.id, content="text", chunk_index=0)
        quiz = Quiz(book_id=book.id, chapter_id=chapter.id, q_type="short", question="Q", answer="A")
        note = Note(book_id=book.id, chapter_id=chapter.id, page=1, content="note")
        node = KnowledgeNode(title="source", book_id=book.id, chapter_id=chapter.id)
        db.add_all([chunk, quiz, note, node])
        db.flush()
        db.add_all([
            Attempt(quiz_id=quiz.id, user_answer="A", is_correct=1),
            ImportTask(id="import-delete-lifecycle", book_id=book.id, name="import", status="done"),
            LiteratureAccessAttempt(query="doi", status="done", book_id=book.id),
            KnowledgeNode(title="external", book_id=other.id, ref_node_id=node.id),
            Annotation(book_id=other.id, page=1, rect_json="[]", knowledge_node_id=node.id),
        ])
        db.commit()
        book_id, other_id = book.id, other.id

        delete_book(book_id, db)

        assert db.get(Book, book_id) is None
        assert db.get(ImportTask, "import-delete-lifecycle") is None
        audit = db.query(LiteratureAccessAttempt).filter_by(query="doi").one()
        assert audit.book_id is None
        external = db.query(KnowledgeNode).filter_by(book_id=other_id).one()
        assert external.ref_node_id is None
        annotation = db.query(Annotation).filter_by(book_id=other_id).one()
        assert annotation.knowledge_node_id is None
        delete_book(other_id, db)
    finally:
        db.close()


def test_reparse_keeps_old_version_until_atomic_activation(monkeypatch):
    """重解析入口不再先删数据；只有激活事务成功后才切换正文并重映射用户引用。"""
    import backend.app.api.books as books_api
    from backend.app.core.database import SessionLocal
    from backend.app.models import Book, Chapter, Chunk, KnowledgeNode, Note, Quiz
    from backend.app.services.book_lifecycle import (
        activate_staged_version,
        stage_chapters,
        stage_chunks,
        start_staging_version,
    )
    from backend.app.services.rag import fts
    from backend.app.services.source_identity import content_hash, verify_chunk_ref

    monkeypatch.setattr(
        books_api, "submit_unique", lambda *args, **kwargs: SimpleNamespace(id="reimport-test")
    )
    db = SessionLocal()
    try:
        book = Book(title="Reparse lifecycle", file_path="missing.pdf", file_type="pdf", status="ready")
        db.add(book)
        db.flush()
        chapter = Chapter(book_id=book.id, title="Old", level=1, order_index=0)
        db.add(chapter)
        db.flush()
        old_chunk = Chunk(book_id=book.id, chapter_id=chapter.id, content="old", chunk_index=0)
        db.add_all([
            old_chunk,
            Note(book_id=book.id, chapter_id=chapter.id, page=1, content="keep"),
            Quiz(book_id=book.id, chapter_id=chapter.id, q_type="short", question="keep", answer="yes"),
            KnowledgeNode(title="keep", book_id=book.id, chapter_id=chapter.id),
        ])
        db.commit()
        book_id = book.id
        old_chunk_id = old_chunk.id
        old_hash = content_hash("old")

        # 1) 重解析入口只提交任务，不破坏任何已有内容。
        assert books_api.reparse_book(book_id, db) == {"task_id": "reimport-test"}
        assert db.query(Chapter).filter_by(book_id=book_id).count() == 1
        assert db.query(Chunk).filter_by(book_id=book_id).count() == 1
        assert db.get(Book, book_id).status == "ready"
        assert db.query(Note).filter_by(book_id=book_id).one().chapter_id == chapter.id
        assert db.query(Quiz).filter_by(book_id=book_id).one().chapter_id == chapter.id
        assert db.query(KnowledgeNode).filter_by(book_id=book_id).one().chapter_id == chapter.id

        # 2) 新解析产物写入暂存区时，旧正文仍可读、旧引用仍有效。
        version = start_staging_version(db, book_id)
        staged = stage_chapters(db, version, [{
            "title": "Old", "level": 1, "parent_id": None, "order_index": 0,
            "start_page": 1, "end_page": 2,
        }])
        stage_chunks(db, version, [{
            "chapter_id": staged[0].id, "content": "brand new text",
            "page_start": 2, "page_end": 2, "chunk_index": 0, "word_count": 3,
        }])
        db.commit()
        assert db.get(Chunk, old_chunk_id).content == "old"
        assert db.get(Book, book_id).status == "ready"

        # 3) 激活事务：旧分块归档、新正文与 FTS 同事务生效，用户章节引用按稳定身份重映射。
        summary = activate_staged_version(db, book_id)
        db.commit()
        new_book = db.get(Book, book_id)
        assert new_book.status == "ready"
        assert summary["version_uid"]
        assert new_book.active_source_version_id is not None
        assert db.query(Chunk).filter_by(book_id=book_id).one().content == "brand new text"
        new_chapter = db.query(Chapter).filter_by(book_id=book_id).one()
        assert db.query(Note).filter_by(book_id=book_id).one().chapter_id == new_chapter.id
        assert db.query(Quiz).filter_by(book_id=book_id).one().chapter_id == new_chapter.id
        assert db.query(KnowledgeNode).filter_by(book_id=book_id).one().chapter_id == new_chapter.id
        hits = fts.search("brand new text", book_id=book_id)
        assert [hit["chunk_id"] for hit in hits["items"]] == [db.query(Chunk).filter_by(book_id=book_id).one().id]

        # 4) 旧编号即使被复用也不能静默指向新正文：
        #    带引用时指纹 → 返回归档原文并标 stale；无指纹 → needs_review。
        stale = verify_chunk_ref(db, book_id, old_chunk_id, expected_hash=old_hash)
        assert stale["status"] == "stale"
        assert stale["content"] == "old"
        assert stale["identity_verified"] is True
        assert verify_chunk_ref(db, book_id, old_chunk_id)["status"] == "needs_review"
        books_api.delete_book(book_id, db)
    finally:
        db.close()
