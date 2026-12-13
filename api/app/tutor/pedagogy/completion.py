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

from app import review_store
from app.database_models import (
    ActivityDay,
    LearningSession,
    QuestionProgress,
    User,
)
from app.session_questions import session_questions
from app.time_utils import app_zone

from .grading import build_summary
from .streak import to_local_date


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


def _attach_records(
    db: Session,
    summary: dict,
    session: LearningSession,
    progress_rows: list[QuestionProgress],
    completed_at: datetime,
) -> None:
    """Merge the student's personal bests into the summary JSON.

    Duration and exact-point counts against prior completed sessions of the
    same kind and chapter; naive SQLite datetimes normalized first. No schema
    of its own - the summary dict carries it.
    """
    started_at = session.started_at
    if started_at is None:
        return
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=UTC)
    summary["records"] = _session_records(
        db,
        session,
        duration_seconds=max(1, int((completed_at - started_at).total_seconds())),
        points_exact=sum(
            1
            for row in progress_rows
            for state in (row.chunk_states or {}).values()
            if state == "correct"
        ),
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

    questions = session_questions(db, session)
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
    xp_earned = _earned_xp(db, session, summary)
    completed_at = datetime.now(UTC)

    _attach_records(db, summary, session, progress_rows, completed_at)

    claim = db.execute(
        update(LearningSession)
        .where(
            LearningSession.id == session.id,
            LearningSession.status != "completed",
        )
        .values(
            summary=summary,
            status="completed",
            completed_at=completed_at,
            xp_earned=xp_earned,
        )
        .returning(LearningSession.id)
    )
    finalized = claim.first() is not None

    if finalized:
        # XP, the activity day, and the review schedule commit together, in
        # this transaction.
        db.execute(update(User).where(User.id == session.student_id).values(xp=User.xp + xp_earned))
        _record_activity_day(db, session.student_id, completed_at)
        # The finalize winner owns the schedule write; a lost race skips it.
        # The store is bound as a module, not the function: it imports the
        # pure review rules through this package, so a from-import here
        # would close an import cycle at module level.
        review_store.apply_review_schedule(db, session)

    db.commit()
    db.refresh(session)

    return LessonCompletion(
        summary=session.summary if session.summary is not None else summary,
        covered=covered_count,
        xp_earned=session.xp_earned or 0,
        finalized=finalized,
    )
