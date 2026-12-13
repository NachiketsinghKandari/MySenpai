"""The spaced-review ladder: pure rules, one due-language picker.

A finalized session that practised a question leaves one schedule row per
(student, question) - written by the store (``app/review_store.py``) through
these rules: a clean answer pushes the next due date down the interval ladder,
a partial answer lands it today, and a practice-only or forgotten answer
resets the ladder and counts a lapse. There is no row for a question the
student never practised, so absence means "not due".

This module stays pure: no engine, no DB session, no provider.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Annotation-only: the rules read attributes off these rows but never
    # query or construct them, so this module imports no DB code at runtime.
    from app.database_models import QuestionProgress, QuestionReviewState

# Days until the next review after each consecutive clean answer. The first
# clean answer is due tomorrow; a fifth is due in five weeks.
INTERVAL_LADDER_DAYS = (1, 3, 7, 16, 35)

# The wire id of the synthesized chapter a review session reports as.
REVIEW_CHAPTER_ID = "review"


def clean_interval_days(repetitions: int) -> int:
    """Days until the next due date after ``repetitions`` consecutive cleans."""
    index = max(0, min(repetitions - 1, len(INTERVAL_LADDER_DAYS) - 1))
    return INTERVAL_LADDER_DAYS[index]


def outcome_of(progress: QuestionProgress) -> str:
    """``clean`` | ``partial`` | ``practice``, from one question's record.

    A point the coach helped with keeps its ``assisted`` trace in the stored
    states (``grading.evaluate_answer`` no longer upgrades it), so a guided
    completion lands as ``partial`` - due today - and never as ``clean``.
    """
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
