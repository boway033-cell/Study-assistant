"""刷题 API（docs/03-api.md §4）"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models import Attempt, Book, Chapter, Quiz
from backend.app.schemas import (
    AttemptReq,
    AttemptResp,
    QuizGenReq,
    QuizImportItem,
    QuizImportReq,
    QuizListItem,
    QuizListResp,
    SelfGradeReq,
)
from backend.app.worker.tasks import submit

router = APIRouter(prefix="/api", tags=["quizzes"])


def _parse_options(options_json: str | None) -> list[str] | None:
    if not options_json:
        return None
    try:
        data = json.loads(options_json)
        if isinstance(data, list):
            return [str(x) for x in data]
        return None
    except json.JSONDecodeError:
        return None


@router.post("/books/{book_id}/generate-quizzes")
def generate_quizzes(book_id: int, req: QuizGenReq | None = None, db: Session = Depends(get_db)):
    """AI 分析教材内容生成题目（后台任务）：默认全章节，可按章节筛选。"""
    from backend.app.services.llm import LLMRouter, load_llm_config

    book = db.get(Book, book_id)
    if not book:
        raise HTTPException(404, "书籍不存在")
    if book.status != "ready":
        raise HTTPException(409, "书籍尚未解析完成")

    q = select(Chapter).where(Chapter.book_id == book_id)
    if req is not None and req.chapter_ids:
        q = q.where(Chapter.id.in_(req.chapter_ids))
    chapters = db.scalars(q.order_by(Chapter.order_index)).all()
    if not chapters:
        raise HTTPException(400, "书籍没有章节")
    selected_ids = [chapter.id for chapter in chapters]
    if req and req.chapter_ids and set(req.chapter_ids) - set(selected_ids):
        raise HTTPException(400, "部分章节不存在或不属于当前书籍")

    async def run(record):
        from backend.app.core.database import SessionLocal
        from backend.app.services.knowledge_base import get_context_for_quiz
        # 后台线程独立 Session（不共享请求级 Session，避免生命周期/线程安全问题）
        db2 = SessionLocal()
        try:
            chs = db2.scalars(
                select(Chapter).where(Chapter.book_id == book_id, Chapter.id.in_(selected_ids))
                .order_by(Chapter.order_index)
            ).all()
            if len(chs) != len(selected_ids):
                raise ValueError("章节已更新，请重新选择出题范围")
            # 从数据库读取当前通用模型路由，尊重用户选择的模型 ID。
            cfg = load_llm_config(db2, "utility")
            provider = LLMRouter.get("auto", cfg)
            created = 0
            for i, ch in enumerate(chs):
                record.progress = i / len(chs) if chs else 0
                record.stage = f"生成题目: {ch.title}"
                # 使用知识事实层：优先用深度分析缓存的章节总结 + 原文片段
                material = get_context_for_quiz(db2, book_id, ch.id, max_chars=4000)
                if not material.strip():
                    continue
                prompt = [
                    {"role": "system", "content": (
                        "你是专业课出题老师。根据教材片段，生成 5 道单项选择题和 5 道简答题。"
                        "只输出 JSON 数组，格式："
                        '[{"type":"choice","question":"题干","options":["A.…","B.…","C.…","D.…"],'
                        '"answer":"A","explanation":"解析"},'
                        '{"type":"short","question":"题干","answer":"参考答案","explanation":"要点"}]'
                    )},
                    {"role": "user", "content": material},
                ]
                answer = ""
                try:
                    async for delta in provider.stream_chat(prompt):
                        answer += delta
                    from backend.app.services.llm import parse_json_response
                    data = parse_json_response(answer)
                    for item in data[:10]:
                        q_type = "choice" if item.get("type") == "choice" else "short"
                        opts = item.get("options")
                        db2.add(Quiz(
                            book_id=book_id, chapter_id=ch.id, q_type=q_type,
                            question=str(item.get("question", "")),
                            options_json=json.dumps(opts, ensure_ascii=False) if opts else None,
                            answer=str(item.get("answer", "")),
                            explanation=item.get("explanation"),
                            source="auto",
                        ))
                        created += 1
                    db2.commit()
                except Exception:  # noqa: BLE001
                    continue
            return {"generated": created}
        finally:
            db2.close()

    record = submit("quizzes", run, book_id=book_id)
    return {"task_id": record.id, "estimated": len(chapters) * 10}


@router.post("/quizzes/batch-import")
def batch_import(req: QuizImportReq, db: Session = Depends(get_db)):
    """导入题目（AI 生成预览确认后调用，P1 支持）。"""
    count = 0
    for item in req.quizzes:
        quiz = Quiz(
            book_id=item.chapter_id and db.get(Chapter, item.chapter_id).book_id if item.chapter_id else None,
            chapter_id=item.chapter_id, q_type=item.q_type, question=item.question,
            options_json=item.options_json, answer=item.answer, explanation=item.explanation,
            source="manual",
        )
        if quiz.book_id is None:
            raise HTTPException(400, "chapter_id 无效或未提供")
        db.add(quiz)
        count += 1
    db.commit()
    return {"imported": count}


@router.get("/quizzes", response_model=QuizListResp)
def list_quizzes(
    book_id: int | None = Query(default=None),
    chapter_id: int | None = Query(default=None),
    q_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = select(Quiz)
    if book_id:
        q = q.where(Quiz.book_id == book_id)
    if chapter_id:
        q = q.where(Quiz.chapter_id == chapter_id)
    if q_type:
        q = q.where(Quiz.q_type == q_type)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    quizzes = db.scalars(q.order_by(Quiz.id).offset((page - 1) * page_size).limit(page_size)).all()

    items = []
    for quiz in quizzes:
        book = db.get(Book, quiz.book_id)
        chapter = db.get(Chapter, quiz.chapter_id) if quiz.chapter_id else None
        items.append(QuizListItem(
            id=quiz.id, q_type=quiz.q_type, question=quiz.question,
            options=_parse_options(quiz.options_json), difficulty=quiz.difficulty,
            book_title=book.title if book else "",
            chapter_title=chapter.title if chapter else None,
        ))
    return QuizListResp(total=total, items=items)


@router.post("/quizzes/{quiz_id}/attempt", response_model=AttemptResp)
def attempt(quiz_id: int, req: AttemptReq, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(404, "题目不存在")

    user_answer = req.user_answer.strip()
    if quiz.q_type in ("choice", "blank"):
        # 选择/填空：忽略大小写与首尾空白比对
        is_correct = user_answer.upper() == quiz.answer.strip().upper()
    else:
        # 简答：不自动判分，需自评
        is_correct = 0
        db.add(Attempt(quiz_id=quiz_id, user_answer=user_answer, is_correct=0, is_self_graded=1))
        db.commit()
        return AttemptResp(is_correct=False, answer=quiz.answer, explanation=quiz.explanation)

    db.add(Attempt(quiz_id=quiz_id, user_answer=user_answer, is_correct=1 if is_correct else 0))
    db.commit()

    # 正确率统计
    correct = db.scalar(
        select(func.count()).select_from(Attempt).where(Attempt.quiz_id == quiz_id, Attempt.is_correct == 1)
    ) or 0
    total = db.scalar(
        select(func.count()).select_from(Attempt).where(Attempt.quiz_id == quiz_id)
    ) or 1
    return AttemptResp(
        is_correct=is_correct, answer=quiz.answer, explanation=quiz.explanation,
        correct_rate=round(correct / total, 2),
    )


@router.post("/quizzes/{quiz_id}/self-grade", response_model=AttemptResp)
def self_grade(quiz_id: int, req: SelfGradeReq, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(404, "题目不存在")
    db.add(Attempt(quiz_id=quiz_id, user_answer="", is_correct=1 if req.is_correct else 0, is_self_graded=1))
    db.commit()
    return AttemptResp(
        is_correct=req.is_correct, answer=quiz.answer, explanation=quiz.explanation,
    )


@router.get("/quizzes/wrong", response_model=QuizListResp)
def wrong_quizzes(
    book_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """错题本：最近一次作答错误的题目。"""
    sub = (
        select(
            Attempt.quiz_id,
            Attempt.is_correct,
            func.row_number().over(
                partition_by=Attempt.quiz_id, order_by=Attempt.answered_at.desc()
            ).label("rn"),
        ).subquery()
    )
    latest_wrong = select(sub.c.quiz_id).where(sub.c.rn == 1, sub.c.is_correct == 0)
    q = select(Quiz).where(Quiz.id.in_(latest_wrong))
    if book_id:
        q = q.where(Quiz.book_id == book_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    quizzes = db.scalars(q.order_by(Quiz.id).offset((page - 1) * page_size).limit(page_size)).all()
    items = []
    for quiz in quizzes:
        book = db.get(Book, quiz.book_id)
        chapter = db.get(Chapter, quiz.chapter_id) if quiz.chapter_id else None
        items.append(QuizListItem(
            id=quiz.id, q_type=quiz.q_type, question=quiz.question,
            options=_parse_options(quiz.options_json), difficulty=quiz.difficulty,
            book_title=book.title if book else "",
            chapter_title=chapter.title if chapter else None,
        ))
    return QuizListResp(total=total, items=items)


@router.patch("/quizzes/{quiz_id}")
def update_quiz(quiz_id: int, req: dict, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(404, "题目不存在")
    for key in ("question", "answer", "explanation", "difficulty"):
        if key in req and req[key] is not None:
            setattr(quiz, key, req[key])
    db.commit()
    return {"id": quiz.id, "ok": True}


@router.delete("/quizzes/{quiz_id}", status_code=204)
def delete_quiz(quiz_id: int, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(404, "题目不存在")
    db.delete(quiz)
    db.commit()


@router.delete("/books/{book_id}/quizzes", status_code=204)
def clear_book_quizzes(book_id: int, db: Session = Depends(get_db)):
    """清除某本书的全部题目（含作答记录）。"""
    from backend.app.models import Attempt as _Attempt
    ids = db.scalars(select(Quiz.id).where(Quiz.book_id == book_id)).all()
    if ids:
        db.query(_Attempt).filter(_Attempt.quiz_id.in_(ids)).delete(synchronize_session=False)
        db.query(Quiz).filter(Quiz.book_id == book_id).delete(synchronize_session=False)
    db.commit()
