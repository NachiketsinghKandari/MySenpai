"""One way to close a lesson.

HTTP and both voice sockets used to carry their own copy of the summary,
coverage and XP rules. That drift is how a session could be completed twice
and award XP twice. This module owns the close: compute the summary once,
claim the session with a conditional update, and only the winner adds XP.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from app.database_models import (
    ActivityDay,
    LearningSession,
    Question,
    QuestionProgress,
    User,
)
from app.session_questions import ordered_session_questions
from app.time_utils import app_zone

from .grading import build_summary
from .review_state import enrich_session_summary, outcomes_for_session, upsert_review_states
from .streak import to_local_date


def _record_winner(
    db: Session,
    session: LearningSession,
    covered_count: int,
    xp_earned: int,
    finalized_at: datetime,
) -> None:
    """Winner-only writes: XP/activity-day ledger and spaced-review states."""
    # No XP anywhere in review surfaces (D10/D23); the activity day still
    # counts the day practised (weekly streak, PR #26). finalize_lesson
    # also forces the claimed xp_earned to 0 for a review row.
    if (getattr(session, "kind", None) or "chapter") != "review":
        db.execute(update(User).where(User.id == session.student_id).values(xp=User.xp + xp_earned))
    _record_activity_day(db, session.student_id, finalized_at)
    upsert_review_states(db, session, outcomes_for_session(db, session), finalized_at)


@dataclass(frozen=True)
class LessonCompletion:
    summary: dict
    covered: int
    xp_earned: int
    finalized: bool


def _previously_completed_question_ids(
    db: Session, student_id: str, exclude_session_id: str
) -> set[str]:
    """Questions this student already covered in an earlier completed session.

    The stored summary is the record; sessions whose summary is missing
    fall back to their completed ``QuestionProgress`` rows.
    """
    prior_sessions = list(
        db.scalars(
            select(LearningSession).where(
                LearningSession.student_id == student_id,
                LearningSession.status == "completed",
                LearningSession.id != exclude_session_id,
            )
        ).all()
    )
    completed: set[str] = set()
    fallback_session_ids: list[str] = []
    for prior in prior_sessions:
        summary = prior.summary if isinstance(prior.summary, dict) else None
        rows = summary.get("questions") if summary else None
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict) and row.get("complete"):
                    question_id = row.get("question_id")
                    if question_id:
                        completed.add(str(question_id))
        else:
            fallback_session_ids.append(prior.id)
    if fallback_session_ids:
        for question_id in db.scalars(
            select(QuestionProgress.question_id).where(
                QuestionProgress.session_id.in_(fallback_session_ids),
                QuestionProgress.complete.is_(True),
            )
        ).all():
            completed.add(str(question_id))
    return completed


def _xp_for_summary(summary: dict, previously_completed: set[str]) -> int:
    """Tiered XP: covered 10 first time / 5 after, partial scaled to chunks."""
    total = 0
    for row in summary.get("questions") or []:
        if not isinstance(row, dict):
            continue
        landed = row.get("landed") or []
        chunks = row.get("chunks") or []
        if row.get("complete"):
            total += 5 if str(row.get("question_id")) in previously_completed else 10
        elif landed and chunks:
            total += max(1, math.floor(5 * len(landed) / len(chunks) + 0.5))
    return total


def _earned_xp(db: Session, session: LearningSession, summary: dict) -> int:
    previously = _previously_completed_question_ids(db, session.student_id, session.id)
    return _xp_for_summary(summary, previously)


def _record_activity_day(db: Session, student_id: str, completed_at: datetime) -> None:
    """One local day per student; OR IGNORE absorbs same-day repeats/races."""
    db.execute(
        insert(ActivityDay)
        .prefix_with("OR IGNORE")
        .values(user_id=student_id, local_date=to_local_date(completed_at, app_zone()))
    )


def finalize_lesson(db: Session, session: LearningSession) -> LessonCompletion:
    """Close ``session`` once and award its XP atomically.

    The conditional update is the race guard: a second caller (the HTTP
    ``/end`` route versus a socket, for example) updates zero rows and returns
    the winner's summary without touching ``users.xp``. ``RETURNING`` is used
    instead of ``rowcount`` because the Turso serverless driver does not expose
    a meaningful row count.
    """
    db.flush()

    # populate_existing below: this Session identity map may hold
    # progress rows loaded before another connection committed fresher
    # grades; the re-read yields the committed truth, not a snapshot.
    # The snapshot order (position, then number) covers chapter sessions
    # and mixed-chapter review sets alike.
    questions = ordered_session_questions(db, session)
    progress_rows = list(
        db.scalars(
            select(QuestionProgress)
            .where(QuestionProgress.session_id == session.id)
            .execution_options(populate_existing=True)
        ).all()
    )
    progress_map = {
        row.question_id: {
            "landed": list(row.landed_labels or []),
            "missing": list(row.missing_labels or []),
            "chunk_states": dict(row.chunk_states or {}),
            "complete": bool(row.complete),
        }
        for row in progress_rows
    }

    summary = build_summary(questions, progress_map, language=session.language)
    # Additive only (words said, subject names, per-question provenance).
    enrich_session_summary(db, session, questions, summary)
    covered_count = int(summary["completed_questions"])
    # No XP anywhere in review (D10/D23): the claim value is forced to 0
    # here and _record_winner never touches users.xp for a review row.
    is_review = (getattr(session, "kind", None) or "chapter") == "review"
    xp_earned = 0 if is_review else _earned_xp(db, session, summary)
    finalized_at = datetime.now(UTC)

    claim = db.execute(
        update(LearningSession)
        .where(
            LearningSession.id == session.id,
            LearningSession.status != "completed",
        )
        .values(
            summary=summary,
            status="completed",
            completed_at=finalized_at,
            xp_earned=xp_earned,
        )
        .returning(LearningSession.id)
    )
    finalized = claim.first() is not None

    if finalized:
        _record_winner(db, session, covered_count, xp_earned, finalized_at)

    db.commit()
    db.refresh(session)

    return LessonCompletion(
        summary=session.summary if session.summary is not None else summary,
        covered=covered_count,
        xp_earned=session.xp_earned or 0,
        finalized=finalized,
    )
