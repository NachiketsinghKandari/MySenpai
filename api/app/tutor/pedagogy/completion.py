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

from app.database_models import LearningSession, QuestionProgress, User
from app.review_store import apply_review_schedule
from app.session_questions import session_questions

from .grading import build_summary


@dataclass(frozen=True)
class LessonCompletion:
    summary: dict
    covered: int
    xp_earned: int
    finalized: bool


def _session_records(
    db: Session, session: LearningSession, *, duration_seconds: int, points_exact: int
) -> dict:
    """The student's bests at this kind of session, before this one counts.

    Keyed by (student, kind, chapter), so a chapter's records never mix with
    the mixed-review deck's and a review races only other reviews.
    """
    prior_rows = db.execute(
        select(
            LearningSession.id,
            LearningSession.started_at,
            LearningSession.completed_at,
        ).where(
            LearningSession.student_id == session.student_id,
            LearningSession.kind == session.kind,
            LearningSession.chapter_id == session.chapter_id,
            LearningSession.status == "completed",
            LearningSession.id != session.id,
        )
    ).all()
    durations = [
        max(1, int((row.completed_at - row.started_at).total_seconds()))
        for row in prior_rows
        if row.started_at and row.completed_at
    ]
    previous_fastest = min(durations) if durations else None
    exact_by_session: dict[str, int] = {}
    if prior_rows:
        for row in db.scalars(
            select(QuestionProgress).where(
                QuestionProgress.session_id.in_([row.id for row in prior_rows])
            )
        ).all():
            states = (row.chunk_states or {}).values()
            exact_by_session[row.session_id] = (
                exact_by_session.get(row.session_id, 0)
                + sum(1 for state in states if state == "correct")
            )
    previous_most = max(exact_by_session.values()) if exact_by_session else None
    return {
        "duration_seconds": duration_seconds,
        "is_fastest": previous_fastest is not None and duration_seconds < previous_fastest,
        "previous_fastest_seconds": previous_fastest,
        "points_exact": points_exact,
        "is_most_exact": previous_most is not None and points_exact > previous_most,
        "previous_most_exact": previous_most,
    }


def finalize_lesson(db: Session, session: LearningSession) -> LessonCompletion:
    """Close ``session`` once and award its XP atomically.

    The conditional update is the race guard: a second caller (the HTTP
    ``/end`` route versus a socket, for example) updates zero rows and returns
    the winner's summary without touching ``users.xp``. ``RETURNING`` is used
    instead of ``rowcount`` because the Turso serverless driver does not expose
    a meaningful row count.
    """
    db.flush()

    questions = session_questions(db, session)
    progress_rows = list(
        db.scalars(select(QuestionProgress).where(QuestionProgress.session_id == session.id)).all()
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

    now = datetime.now(UTC)
    # Personal bests ride on the summary JSON - no schema of their own.
    started_at = session.started_at
    if started_at is not None:
        # SQLite returns naive datetimes; the ladder needs one clock.
        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=UTC)
        summary["records"] = _session_records(
            db,
            session,
            duration_seconds=max(1, int((now - started_at).total_seconds())),
            points_exact=sum(
                1
                for row in progress_rows
                for state in (row.chunk_states or {}).values()
                if state == "correct"
            ),
        )

    claim = db.execute(
        update(LearningSession)
        .where(
            LearningSession.id == session.id,
            LearningSession.status != "completed",
        )
        .values(
            summary=summary,
            status="completed",
            completed_at=now,
            xp_earned=xp_earned,
        )
        .returning(LearningSession.id)
    )
    finalized = claim.first() is not None

    if finalized:
        db.execute(update(User).where(User.id == session.student_id).values(xp=User.xp + xp_earned))
        # The finalize winner owns the schedule write; a lost race skips it.
        apply_review_schedule(db, session)

    db.commit()
    db.refresh(session)

    return LessonCompletion(
        summary=session.summary if session.summary is not None else summary,
        covered=covered_count,
        xp_earned=session.xp_earned or 0,
        finalized=finalized,
    )
