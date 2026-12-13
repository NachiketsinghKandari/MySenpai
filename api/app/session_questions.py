"""The questions of one session, in the order the child meets them.

Leaf module (models/SQLAlchemy only): chapter sessions historically ordered
by ``Question.number`` within the chapter, while a review set spans chapters
and has no shared numbering. ``QuestionProgress.position`` (0-based) is
therefore the primary order and ``Question.number`` the fallback for rows
created before stamping began.

A chapter session with no progress rows at all (rows created directly in
tests or before progress existed) falls back to the chapter query, so its
order is exactly the historical one. Review sessions always snapshot
progress rows at creation, so they never take that fallback.
"""

from __future__ import annotations

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from .database_models import (
    Chapter,
    LearningSession,
    Question,
    QuestionProgress,
    QuestionReviewState,
    Subject,
)


def ordered_session_questions(db: Session, session: LearningSession) -> list[Question]:
    """Questions practised in ``session``, position first (NULLs last)."""
    nulls_last = case((QuestionProgress.position.is_(None), 1), else_=0)
    rows = db.execute(
        select(Question)
        .join(QuestionProgress, QuestionProgress.question_id == Question.id)
        .join(Chapter, Chapter.id == Question.chapter_id)
        .join(Subject, Subject.id == Chapter.subject_id)
        .where(QuestionProgress.session_id == session.id)
        .order_by(nulls_last, QuestionProgress.position, Question.number, Question.id)
    ).scalars().all()
    if rows or not getattr(session, "chapter_id", None):
        return list(rows)
    # Legacy chapter session without snapshot rows: the chapter query below
    # is the order every reader used before positions existed.
    return list(
        db.scalars(
            select(Question)
            .where(Question.chapter_id == session.chapter_id)
            .order_by(Question.number, Question.id)
        ).all()
    )


def ordered_progress_rows(db: Session, session_id: str) -> list[QuestionProgress]:
    """One session's progress rows in session order (position, then number)."""
    nulls_last = case((QuestionProgress.position.is_(None), 1), else_=0)
    return list(
        db.scalars(
            select(QuestionProgress)
            .join(Question, Question.id == QuestionProgress.question_id)
            .where(QuestionProgress.session_id == session_id)
            .order_by(nulls_last, QuestionProgress.position, Question.number, Question.id)
        ).all()
    )


def snapshot_chapters(db: Session, questions: list[Question]) -> list[Chapter]:
    """Distinct chapters of ``questions`` in first-appearance order."""
    seen: set[str] = set()
    chapters: list[Chapter] = []
    for question in questions:
        if question.chapter_id in seen:
            continue
        seen.add(question.chapter_id)
        chapter = db.get(Chapter, question.chapter_id)
        if chapter is not None:
            chapters.append(chapter)
    return chapters


def question_sources(db: Session, questions: list[Question]) -> dict[str, dict]:
    """Per-question provenance (chapter/subject) keyed by question id."""
    chapters = {chapter.id: chapter for chapter in snapshot_chapters(db, questions)}
    subjects: dict[str, Subject | None] = {}
    sources: dict[str, dict] = {}
    for question in questions:
        chapter = chapters.get(question.chapter_id)
        if chapter is None:
            sources[question.id] = {
                "chapter_id": question.chapter_id,
                "chapter_title": None,
                "subject_id": None,
                "subject_name": None,
            }
            continue
        if chapter.subject_id not in subjects:
            subjects[chapter.subject_id] = db.get(Subject, chapter.subject_id)
        subject = subjects[chapter.subject_id]
        sources[question.id] = {
            "chapter_id": chapter.id,
            "chapter_title": chapter.title,
            "subject_id": chapter.subject_id,
            "subject_name": subject.name if subject else None,
        }
    return sources


def load_session_context(db: Session, session: LearningSession):
    """(chapter, questions, question sources, review states) for a session.

    The chapter is None only for a review session; a chapter session whose
    chapter row is gone keeps raising exactly as the tutor always has.
    """
    chapter_id = getattr(session, "chapter_id", None)
    chapter = db.get(Chapter, chapter_id) if chapter_id else None
    if chapter_id and not chapter:
        raise RuntimeError("Chapter missing")
    questions = ordered_session_questions(db, session)
    return (
        chapter,
        questions,
        question_sources(db, questions),
        review_state_map(
            db,
            getattr(session, "student_id", "") or "",
            [question.id for question in questions],
        ),
    )


def review_state_map(
    db: Session, student_id: str, question_ids: list[str]
) -> dict[str, QuestionReviewState]:
    """Review schedule rows for one student and question set."""
    if not student_id or not question_ids:
        return {}
    rows = db.scalars(
        select(QuestionReviewState).where(
            QuestionReviewState.student_id == student_id,
            QuestionReviewState.question_id.in_(question_ids),
        )
    ).all()
    return {row.question_id: row for row in rows}
