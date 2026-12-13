"""The spaced-review ladder, its writer, and the due-set queries.

A finalized session that practised a question leaves one schedule row per
(student, question): a clean answer pushes the next due date down the
interval ladder, a partial answer lands it today, and a practice-only or
forgotten answer resets the ladder and counts a lapse. There is no row for a
question the student never practised, so absence means "not due".

The rules are pure and the writer is called only by the finalize winner
(mirroring ``completion.py``), so a lost race writes nothing twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database_models import (
    Chapter,
    LearningSession,
    Question,
    QuestionProgress,
    QuestionReviewState,
)

# Days until the next review after each consecutive clean answer. The first
# clean answer is due tomorrow; a fifth is due in five weeks.
INTERVAL_LADDER_DAYS = (1, 3, 7, 16, 35)

# How many due questions one mixed review session holds. Long enough to be
# worth opening the microphone; short enough to finish while attention lasts.
REVIEW_SET_LIMIT = 12

# The wire id of the synthesized chapter a review session reports as.
REVIEW_CHAPTER_ID = "review"


def clean_interval_days(repetitions: int) -> int:
    """Days until the next due date after ``repetitions`` consecutive cleans."""
    index = max(0, min(repetitions - 1, len(INTERVAL_LADDER_DAYS) - 1))
    return INTERVAL_LADDER_DAYS[index]


def outcome_of(progress: QuestionProgress) -> str:
    """``clean`` | ``partial`` | ``practice``, from one question's record."""
    if not progress.complete:
        return "practice"
    states = set((progress.chunk_states or {}).values())
    if states & {"assisted", "practiced"}:
        return "partial"
    return "clean"


@dataclass(frozen=True)
class ReviewScheduleStep:
    """The schedule values one more session leaves behind."""

    next_due_at: datetime
    interval_days: int
    repetitions: int
    lapses: int
    last_outcome: str


def plan_step(
    prior: QuestionReviewState | None, outcome: str, *, now: datetime
) -> ReviewScheduleStep:
    """The next schedule values for one outcome, given the prior row."""
    if outcome == "clean":
        repetitions = (prior.repetitions if prior else 0) + 1
        interval = clean_interval_days(repetitions)
        lapses = prior.lapses if prior else 0
    elif outcome == "partial":
        repetitions = prior.repetitions if prior else 0
        interval = 0
        lapses = prior.lapses if prior else 0
    else:  # practice: the answer did not hold; start the ladder over
        repetitions = 0
        interval = 0
        prior_cleans = prior.repetitions if prior else 0
        lapses = (prior.lapses if prior else 0) + (1 if prior_cleans > 0 else 0)
    return ReviewScheduleStep(
        next_due_at=now + timedelta(days=interval),
        interval_days=interval,
        repetitions=repetitions,
        lapses=lapses,
        last_outcome=outcome,
    )


def apply_review_schedule(db: Session, session: LearningSession) -> None:
    """Write one review-state row per question this session practised."""
    now = datetime.now(UTC)
    progress_rows = list(
        db.scalars(
            select(QuestionProgress).where(QuestionProgress.session_id == session.id)
        ).all()
    )
    for progress in progress_rows:
        # A question the child never reached gets no schedule row.
        if not progress.attempts:
            continue
        outcome = outcome_of(progress)
        prior = db.scalar(
            select(QuestionReviewState).where(
                QuestionReviewState.student_id == session.student_id,
                QuestionReviewState.question_id == progress.question_id,
            )
        )
        step = plan_step(prior, outcome, now=now)
        if prior:
            prior.next_due_at = step.next_due_at
            prior.interval_days = step.interval_days
            prior.repetitions = step.repetitions
            prior.lapses = step.lapses
            prior.last_practised_at = now
            prior.last_outcome = step.last_outcome
            prior.last_session_id = session.id
            if outcome == "clean":
                prior.last_clean_at = now
        else:
            db.add(
                QuestionReviewState(
                    student_id=session.student_id,
                    question_id=progress.question_id,
                    next_due_at=step.next_due_at,
                    interval_days=step.interval_days,
                    repetitions=step.repetitions,
                    lapses=step.lapses,
                    last_practised_at=now,
                    last_clean_at=now if outcome == "clean" else None,
                    last_outcome=step.last_outcome,
                    last_session_id=session.id,
                )
            )


def due_counts_by_language(
    db: Session, student_id: str, *chapter_filters
) -> dict[str, int]:
    """Due questions per chapter language; no filters means every chapter."""
    now = datetime.now(UTC)
    rows = db.execute(
        select(func.coalesce(Chapter.language, "en"), func.count())
        .select_from(QuestionReviewState)
        .join(Question, Question.id == QuestionReviewState.question_id)
        .join(Chapter, Chapter.id == Question.chapter_id)
        .where(
            QuestionReviewState.student_id == student_id,
            QuestionReviewState.next_due_at <= now,
            *chapter_filters,
        )
        .group_by(func.coalesce(Chapter.language, "en"))
    ).all()
    return {language: count for language, count in rows}


def due_questions(
    db: Session,
    student_id: str,
    language: str,
    *,
    chapter_filters=(),
    limit: int = REVIEW_SET_LIMIT,
) -> list[Question]:
    """The due questions of one language, longest-overdue first."""
    now = datetime.now(UTC)
    return list(
        db.scalars(
            select(Question)
            .join(QuestionReviewState, QuestionReviewState.question_id == Question.id)
            .join(Chapter, Chapter.id == Question.chapter_id)
            .where(
                QuestionReviewState.student_id == student_id,
                QuestionReviewState.next_due_at <= now,
                func.coalesce(Chapter.language, "en") == language,
                *chapter_filters,
            )
            .order_by(QuestionReviewState.next_due_at, Question.number)
            .limit(limit)
        ).all()
    )


def due_count(db: Session, student_id: str) -> int:
    """The student's due total across every chapter and language."""
    now = datetime.now(UTC)
    return int(
        db.scalar(
            select(func.count())
            .select_from(QuestionReviewState)
            .where(
                QuestionReviewState.student_id == student_id,
                QuestionReviewState.next_due_at <= now,
            )
        )
        or 0
    )


def oldest_overdue_days(
    db: Session, student_id: str, language: str, *chapter_filters
) -> int:
    """Days since the oldest due question of one language passed its date.

    The home card's nudge reads this: a set waiting three days is a habit to
    restart, not a failure to scold. 0 when nothing is due.
    """
    now = datetime.now(UTC)
    oldest = db.scalar(
        select(func.min(QuestionReviewState.next_due_at))
        .select_from(QuestionReviewState)
        .join(Question, Question.id == QuestionReviewState.question_id)
        .join(Chapter, Chapter.id == Question.chapter_id)
        .where(
            QuestionReviewState.student_id == student_id,
            QuestionReviewState.next_due_at <= now,
            func.coalesce(Chapter.language, "en") == language,
            *chapter_filters,
        )
    )
    if oldest is None:
        return 0
    if oldest.tzinfo is None:
        oldest = oldest.replace(tzinfo=UTC)
    return max(0, (now - oldest).days)


def pick_review_language(counts: dict[str, int], preferred: str | None) -> str | None:
    """One language per review session: preferred first, then the biggest set.

    A session speaks with one tutor voice, so a mixed set still spans one
    language. ``counts`` maps chapter language to due-question count.
    """
    if not counts:
        return None
    preferred_code = (preferred or "").strip().lower()
    if preferred_code and counts.get(preferred_code):
        return preferred_code
    return max(counts, key=lambda code: counts[code])
