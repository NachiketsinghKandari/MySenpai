"""Review-schedule transport: the due summary and one mixed review session.

The chapter flow stays in ``routers/sessions.py``. A review session is the
other kind the same client contract (``SessionCreated``) serves, so the
payload builder and the per-question progress factory are shared from there.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..api_schemas import ReviewCreateRequest, ReviewDueOut, SessionCreated
from ..api_serializers import _visible_chapter_filters, review_due_out
from .sessions import created_payload, progress_for
from ..database_models import Enrollment, LearningSession
from ..dependencies import CurrentUser, DbSession
from ..tutor.pedagogy import review_state
from ..tutor.pedagogy.review_state import due_questions, pick_review_language

router = APIRouter(prefix="/api/review", tags=["review"])


def _first_classroom_id(db: Session, user_id: str) -> str | None:
    """The student's first active enrollment, so teachers can see the review."""
    return db.scalar(
        select(Enrollment.classroom_id)
        .where(Enrollment.student_id == user_id, Enrollment.status == "active")
        .order_by(Enrollment.created_at)
        .limit(1)
    )


def _review_language(db: Session, user, requested: str | None) -> str:
    """The requested language, or the student's language with the most due."""
    from ..settings import VOICE_LANGUAGES

    if requested:
        code = requested.strip().lower()
        if code not in VOICE_LANGUAGES:
            raise HTTPException(
                status_code=400, detail="Choose English, Hindi, Hinglish, or Marathi."
            )
        return code
    counts = review_state.due_counts_by_language(
        db, user.id, *_visible_chapter_filters(db, user)
    )
    picked = pick_review_language(counts, user.primary_language)
    if not picked:
        raise HTTPException(status_code=409, detail="Nothing is due for review yet.")
    return picked


@router.get("/due", response_model=ReviewDueOut)
def review_due(user: CurrentUser, db: DbSession) -> ReviewDueOut:
    """What is due for this student, in the language the review will use."""
    return review_due_out(db, user)


@router.post("/sessions", response_model=SessionCreated)
def create_review_session(
    payload: ReviewCreateRequest, user: CurrentUser, db: DbSession
) -> SessionCreated:
    """Resume the open review session, or snapshot the due set into a new one.

    Resuming matters: a child who closes the tab mid-review comes back to the
    same questions, not a freshly drawn set. A brand-new set only forms when
    nothing is open and something is due.
    """
    from ..settings import get_settings

    existing = db.scalar(
        select(LearningSession)
        .where(
            LearningSession.student_id == user.id,
            LearningSession.kind == "review",
            LearningSession.status == "active",
        )
        .order_by(LearningSession.started_at.desc())
    )
    if existing:
        session = existing
        language = (session.language or "en").strip().lower()
    else:
        language = _review_language(db, user, payload.language)
        questions = due_questions(
            db, user.id, language, chapter_filters=_visible_chapter_filters(db, user)
        )
        if not questions:
            raise HTTPException(status_code=409, detail="Nothing is due for review yet.")
        session = LearningSession(
            student_id=user.id,
            chapter_id=None,
            classroom_id=_first_classroom_id(db, user.id),
            language=language,
            kind="review",
            review_scope="mix",
            current_question_index=0,
            status="active",
        )
        db.add(session)
        db.flush()
        # The snapshot is the order: position stamps each question at creation.
        for position, question in enumerate(questions):
            db.add(progress_for(session, question, position=position))
        db.commit()
        db.refresh(session)
    settings = get_settings()
    voice_provider, stt_provider = settings.resolve_voice_providers(language)
    return created_payload(
        db,
        session,
        voice_provider=voice_provider,
        stt_provider=stt_provider,
    )
