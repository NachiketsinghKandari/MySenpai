"""Session creation: chapter create-or-reuse and the review snapshot.

Chapter behaviour is the historical one, plus a stamped 0-based
``position`` on every progress row. A review session snapshots the due
selection itself (``select_due_questions`` already partitions to one
language, most overdue first) and stamps positions the same way, so every
reader downstream orders by position and never by a chapter query.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .api_schemas import SessionCreated, SessionCreateRequest
from .api_serializers import progress_out, question_out, session_chapter_payloads
from .core import authorization as access
from .database_models import (
    Chapter,
    Classroom,
    LearningSession,
    Question,
    QuestionProgress,
    Subject,
    User,
)
from .session_questions import (
    ordered_session_questions,
    question_sources,
    review_state_map,
)
from .settings import VOICE_LANGUAGES
from .tutor.pedagogy.grading import chunk_labels
from .tutor.pedagogy.review_state import select_due_questions


def _progress_for(
    session: LearningSession, question: Question, position: int | None = None
) -> QuestionProgress:
    return QuestionProgress(
        session_id=session.id,
        question_id=question.id,
        stage="ask",
        attempts=0,
        landed_labels=[],
        missing_labels=chunk_labels(question),
        complete=False,
        position=position,
    )


def _voice_language(chapter: Chapter | None) -> str:
    language = ((chapter.language if chapter else None) or "en").strip().lower()
    return language if language in VOICE_LANGUAGES else "en"


def first_question(db: Session, session: LearningSession) -> tuple[Question, QuestionProgress]:
    """The session's current question from its snapshot, progress ensured."""
    questions = ordered_session_questions(db, session)
    if not questions:
        raise HTTPException(status_code=409, detail="This chapter has no questions yet.")
    index = min(session.current_question_index or 0, len(questions) - 1)
    question = questions[index]
    progress = db.scalar(
        select(QuestionProgress).where(
            QuestionProgress.session_id == session.id,
            QuestionProgress.question_id == question.id,
        )
    )
    if not progress:
        progress = _progress_for(session, question, position=index)
        db.add(progress)
        db.commit()
        db.refresh(progress)
    return question, progress


def created_payload(
    db: Session,
    session: LearningSession,
    *,
    voice_provider: str,
    stt_provider: str,
) -> SessionCreated:
    if session.chapter_id and not db.get(Chapter, session.chapter_id):
        raise HTTPException(status_code=500, detail="Chapter missing.")
    questions = ordered_session_questions(db, session)
    chapter_payload, chapters_payload = session_chapter_payloads(db, session, questions)
    question, progress = first_question(db, session)
    states = review_state_map(db, session.student_id, [question.id])
    sources = question_sources(db, [question])
    return SessionCreated(
        session_id=session.id,
        chapter=chapter_payload,
        chapters=chapters_payload,
        kind=getattr(session, "kind", None) or "chapter",
        review_scope=getattr(session, "review_scope", None),
        review_scope_id=getattr(session, "review_scope_id", None),
        minutes=getattr(session, "review_minutes", None),
        total_questions=len(questions),
        question=question_out(question, source=sources.get(question.id)),
        progress=progress_out(
            progress, question, review_state=states.get(question.id)
        ),
        language=session.language,
        voice_provider=voice_provider,
        stt_provider=stt_provider,
    )


def _reuse_chapter_session(db, session, chapter_language, assignment) -> None:
    """Move an open chapter session to this language/class when it changed."""
    changed = False
    if session.language != chapter_language:
        session.language = chapter_language
        changed = True
    # Starting from a class assignment moves the open session to that
    # class, not the first enrollment.
    if assignment and session.assignment_id != assignment.id:
        session.assignment_id = assignment.id
        session.classroom_id = assignment.classroom_id
        changed = True
    if changed:
        db.commit()


def chapter_session(
    db: Session, user: User, payload: SessionCreateRequest
) -> tuple[LearningSession, str]:
    """Create-or-reuse the active chapter session (historical behaviour)."""
    chapter = access.visible_chapter(db, user, payload.chapter_id or "")
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found.")
    # The chapter decides the recitation language; the request field is
    # kept for older clients and intentionally ignored.
    chapter_language = _voice_language(chapter)
    assignment = None
    if payload.assignment_id:
        assignment = access.assignment_for_student(
            db, user, payload.assignment_id, chapter.id
        )
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found.")
    existing = db.scalar(
        select(LearningSession)
        .where(
            LearningSession.student_id == user.id,
            LearningSession.chapter_id == chapter.id,
            LearningSession.status == "active",
        )
        .order_by(LearningSession.started_at.desc())
    )
    if existing:
        _reuse_chapter_session(db, existing, chapter_language, assignment)
        return existing, chapter_language
    classroom = (
        db.get(Classroom, assignment.classroom_id)
        if assignment
        else access.classroom_for_chapter(db, user, chapter.id)
    )
    session = LearningSession(
        student_id=user.id,
        chapter_id=chapter.id,
        classroom_id=classroom.id if classroom else None,
        language=chapter_language,
        assignment_id=assignment.id if assignment else None,
        current_question_index=0,
        status="active",
    )
    db.add(session)
    db.flush()
    questions = db.scalars(
        select(Question).where(Question.chapter_id == chapter.id).order_by(Question.number)
    ).all()
    for position, question in enumerate(questions):
        db.add(_progress_for(session, question, position=position))
    db.commit()
    db.refresh(session)
    return session, chapter_language


def _require_visible_scope(db: Session, user: User, payload: SessionCreateRequest) -> None:
    if payload.scope == "chapter":
        if not access.visible_chapter(db, user, payload.scope_id or ""):
            raise HTTPException(status_code=404, detail="Chapter not found.")
        return
    if payload.scope == "subject":
        subject = db.get(Subject, payload.scope_id or "")
        visible = subject and db.scalar(
            select(Chapter.id)
            .where(
                Chapter.subject_id == subject.id,
                Chapter.published.is_(True),
                access.content_clause(db, user),
            )
            .limit(1)
        )
        if not visible:
            raise HTTPException(status_code=404, detail="Subject not found.")


def review_session(
    db: Session, user: User, payload: SessionCreateRequest
) -> tuple[LearningSession, str]:
    """Create-or-reuse the active review session for this exact scope."""
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Spaced review is for students.")
    _require_visible_scope(db, user, payload)
    questions = select_due_questions(
        db, user, payload.scope, payload.scope_id, payload.minutes, datetime.now(UTC)
    )
    if not questions:
        raise HTTPException(
            status_code=409, detail="Nothing is due for review right now."
        )
    scope_query = [
        LearningSession.student_id == user.id,
        LearningSession.kind == "review",
        LearningSession.review_scope == payload.scope,
        LearningSession.status == "active",
    ]
    if payload.scope == "mix":
        scope_query.append(LearningSession.review_scope_id.is_(None))
    else:
        scope_query.append(LearningSession.review_scope_id == payload.scope_id)
    existing = db.scalar(
        select(LearningSession).where(*scope_query).order_by(LearningSession.started_at.desc())
    )
    if existing:
        return existing, existing.language
    # select_due_questions partitions to one language (the most overdue
    # candidate's), so the first question's chapter sets the session voice.
    first_chapter = db.get(Chapter, questions[0].chapter_id)
    language = _voice_language(first_chapter)
    session = LearningSession(
        student_id=user.id,
        chapter_id=None,
        # No single class owns a mixed set; teacher visibility resolves
        # enrollment + chapter ownership at read time, never this column.
        classroom_id=None,
        language=language,
        assignment_id=None,
        current_question_index=0,
        status="active",
        kind="review",
        review_scope=payload.scope,
        review_scope_id=None if payload.scope == "mix" else payload.scope_id,
        review_minutes=payload.minutes,
    )
    db.add(session)
    db.flush()
    for position, question in enumerate(questions):
        db.add(_progress_for(session, question, position=position))
    db.commit()
    db.refresh(session)
    return session, language
