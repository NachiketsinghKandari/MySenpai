"""Shared helpers for the teacher routers (chapter access and shaping)."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..api_schemas import GlossaryPairOut, TeacherChapterDetail, TeacherChapterQuestion
from ..content.ingestion import comparison_from_chunks
from ..core import authorization as access
from ..database_models import Chapter, Question, Subject, User

def _require_teacher(user: User) -> None:
    if user.role != "teacher":
        raise HTTPException(status_code=403, detail="Teacher account required.")


def _visible_teacher_chapter(db: Session, user: User, chapter_id: str) -> Chapter:
    chapter = access.visible_chapter(db, user, chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found.")
    return chapter


def _editable_chapter(db: Session, user: User, chapter_id: str) -> Chapter:
    chapter = _visible_teacher_chapter(db, user, chapter_id)
    if chapter.teacher_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the teacher who added this chapter can edit it.",
        )
    return chapter


def _chapter_question_out(question: Question) -> TeacherChapterQuestion:
    return TeacherChapterQuestion(
        id=question.id,
        number=question.number,
        kind=question.kind,
        prompt=question.prompt,
        answer=question.expected_answer or "",
        key_points=list(question.key_points or []),
        comparison=comparison_from_chunks(question.recall_chunks or []),
    )


def _teacher_chapter_detail(
    db: Session, user: User, chapter: Chapter
) -> TeacherChapterDetail:
    subject = db.get(Subject, chapter.subject_id)
    questions = list(
        db.scalars(
            select(Question)
            .where(Question.chapter_id == chapter.id)
            .order_by(Question.number)
        ).all()
    )
    return TeacherChapterDetail(
        id=chapter.id,
        title=chapter.title,
        summary=chapter.summary,
        class_level=chapter.class_level,
        language=chapter.language or "en",
        subject_id=chapter.subject_id,
        subject_name=subject.name if subject else "",
        question_count=len(questions),
        can_edit=chapter.teacher_id == user.id,
        questions=[_chapter_question_out(question) for question in questions],
        textbook_text=chapter.textbook_text or "",
        content_kind=chapter.content_kind or "",
        glossary=[
            GlossaryPairOut(word=str(pair.get("word") or ""), meaning=str(pair.get("meaning") or ""))
            for pair in (chapter.glossary or [])
            if isinstance(pair, dict) and pair.get("word") and pair.get("meaning")
        ],
    )
