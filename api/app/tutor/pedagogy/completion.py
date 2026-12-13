"""One way to close a lesson.

HTTP and both voice sockets used to carry their own copy of the summary,
coverage and XP rules. That drift is how a session could be completed twice
and award XP twice. This module owns the close: compute the summary once,
claim the session with a conditional update, and only the winner adds XP.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database_models import LearningSession, Question, QuestionProgress, User

from .grading import build_summary


@dataclass(frozen=True)
class LessonCompletion:
    summary: dict
    covered: int
    xp_earned: int
    finalized: bool


def finalize_lesson(db: Session, session: LearningSession) -> LessonCompletion:
    """Close ``session`` once and award its XP atomically.

    The conditional update is the race guard: a second caller (the HTTP
    ``/end`` route versus a socket, for example) updates zero rows and returns
    the winner's summary without touching ``users.xp``. ``RETURNING`` is used
    instead of ``rowcount`` because the Turso serverless driver does not expose
    a meaningful row count.
    """
    db.flush()

    questions = list(
        db.scalars(
            select(Question)
            .where(Question.chapter_id == session.chapter_id)
            .order_by(Question.number)
        ).all()
    )
    # populate_existing: this Session's identity map may hold progress rows
    # loaded before another connection committed fresher grades for the same
    # learning session. The flush above writes this session's own changes;
    # the re-read then yields the committed truth instead of a stale snapshot.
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
    covered_count = int(summary["completed_questions"])
    xp_earned = 10 * covered_count

    claim = db.execute(
        update(LearningSession)
        .where(
            LearningSession.id == session.id,
            LearningSession.status != "completed",
        )
        .values(
            summary=summary,
            status="completed",
            completed_at=datetime.now(UTC),
            xp_earned=xp_earned,
        )
        .returning(LearningSession.id)
    )
    finalized = claim.first() is not None

    if finalized:
        db.execute(update(User).where(User.id == session.student_id).values(xp=User.xp + xp_earned))

    db.commit()
    db.refresh(session)

    return LessonCompletion(
        summary=session.summary if session.summary is not None else summary,
        covered=covered_count,
        xp_earned=session.xp_earned or 0,
        finalized=finalized,
    )
