"""Spaced review: outcome classification, the interval ladder, due selection.

Pure policy lives here (explicit ``now``, no clock reads) so the finalize
path, the backfill CLI and tests all replay the same rules:

* clean  -> repetitions + 1, interval climbs (1, 3, 7, 14, 30) days and caps;
  the first clean repetition is due again in 1 day.
* not clean (partial or practice) -> repetitions 0, lapses + 1, due in 1 day.
* ``next_due_at`` is the finalize instant plus the interval. No weekend
  roll-forward.

An outcome is read from stored progress only: independently landed labels
count (``assisted``/``practiced`` chunk states do not), a question is covered
exactly when ``is_question_covered`` says so (which keeps the stored
within-budget assisted completion clean), and any read-back (``practiced``
states) is practice, never clean.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import authorization as access
from app.database_models import (
    Chapter,
    LearningSession,
    Question,
    QuestionProgress,
    QuestionReviewState,
    Subject,
    Turn,
    User,
)
from app.session_questions import ordered_session_questions
from app.tutor.text_utils import count_words

from .grading import chunk_labels, is_question_covered

INTERVAL_LADDER_DAYS = (1, 3, 7, 14, 30)
REVIEW_MINUTE_CAPS = {5: 5, 10: 10}
OUTCOMES = ("clean", "partial", "practice")
REVIEW_SCOPES = ("mix", "subject", "chapter")


@dataclass(frozen=True)
class LadderStep:
    repetitions: int
    lapses: int
    interval_days: int
    next_due_at: datetime


@dataclass(frozen=True)
class ReviewOutcome:
    question_id: str
    outcome: str


@dataclass(frozen=True)
class DueCandidate:
    state: QuestionReviewState
    question: Question
    chapter: Chapter
    subject: Subject


def _as_utc(moment: datetime | None) -> datetime | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def interval_for_repetitions(repetitions: int) -> int:
    """Interval after ``repetitions`` clean repetitions (1-based count)."""
    if repetitions <= 0:
        return INTERVAL_LADDER_DAYS[0]
    index = min(repetitions - 1, len(INTERVAL_LADDER_DAYS) - 1)
    return INTERVAL_LADDER_DAYS[index]


def ladder_step(*, outcome: str, repetitions: int, lapses: int, now: datetime) -> LadderStep:
    """Next schedule values after one practised outcome at ``now``."""
    if outcome not in OUTCOMES:
        raise ValueError(f"unknown review outcome: {outcome!r}")
    moment = _as_utc(now) or datetime.now(UTC)
    if outcome == "clean":
        new_repetitions = repetitions + 1
        interval = interval_for_repetitions(new_repetitions)
        new_lapses = lapses
    else:
        new_repetitions = 0
        interval = INTERVAL_LADDER_DAYS[0]
        new_lapses = lapses + 1
    return LadderStep(
        repetitions=new_repetitions,
        lapses=new_lapses,
        interval_days=interval,
        next_due_at=moment + timedelta(days=interval),
    )


def classify_outcome(question, progress) -> str:
    """clean | partial | practice for one stored progress row.

    Covered (per ``is_question_covered`` on independent labels and the stored
    ``complete`` flag) is clean — including a within-budget assisted
    completion, which the tutor stores as complete. A read-back
    (``practiced`` states) is practice even when some points landed
    independently first; some independent points with no read-back is
    partial; nothing independent landed is practice.
    """
    labels = chunk_labels(question)
    if not labels:
        return "practice"
    states = dict(getattr(progress, "chunk_states", None) or {})
    raw_landed = list(getattr(progress, "landed_labels", None) or [])
    independent = [
        label for label in raw_landed if states.get(label) not in {"assisted", "practiced"}
    ]
    grow = list(
        dict.fromkeys(
            list(getattr(progress, "missing_labels", None) or [])
            + [label for label in raw_landed if label not in independent]
        )
    )
    covered = is_question_covered(
        question,
        landed=independent,
        missing=grow,
        complete=bool(getattr(progress, "complete", False)),
    )
    if covered:
        return "clean"
    if any(states.get(label) == "practiced" for label in labels):
        return "practice"
    if independent:
        return "partial"
    return "practice"


def _is_practised(progress: QuestionProgress) -> bool:
    """True when the child actually engaged with this progress row."""
    if int(getattr(progress, "attempts", 0) or 0) > 0:
        return True
    if progress.complete or progress.landed_labels:
        return True
    states = dict(progress.chunk_states or {})
    return any(str(state or "missing") != "missing" for state in states.values())


def outcomes_for_session(db: Session, session: LearningSession) -> list[ReviewOutcome]:
    """Outcomes for the questions practised in ``session``, in session order."""
    questions = ordered_session_questions(db, session)
    progress_rows = db.scalars(
        select(QuestionProgress).where(QuestionProgress.session_id == session.id)
    ).all()
    by_question = {row.question_id: row for row in progress_rows}
    outcomes: list[ReviewOutcome] = []
    for question in questions:
        progress = by_question.get(question.id)
        if progress is None or not _is_practised(progress):
            continue
        outcomes.append(
            ReviewOutcome(
                question_id=question.id,
                outcome=classify_outcome(question, progress),
            )
        )
    return outcomes


def upsert_review_states(
    db: Session, session: LearningSession, outcomes: list[ReviewOutcome], now: datetime
) -> list[QuestionReviewState]:
    """Apply the ladder for ``outcomes``; the caller owns the transaction."""
    moment = _as_utc(now) or datetime.now(UTC)
    states: list[QuestionReviewState] = []
    for outcome in outcomes:
        if outcome.outcome not in OUTCOMES:
            raise ValueError(f"unknown review outcome: {outcome.outcome!r}")
        # populate_existing: a long-lived socket session (expire_on_commit
        # is False) may hold this row from startup; an overlapping session
        # finished elsewhere must win, not be overwritten by stale values.
        state = db.scalar(
            select(QuestionReviewState)
            .where(
                QuestionReviewState.student_id == session.student_id,
                QuestionReviewState.question_id == outcome.question_id,
            )
            .execution_options(populate_existing=True)
        )
        if state is None:
            state = QuestionReviewState(
                student_id=session.student_id,
                question_id=outcome.question_id,
                next_due_at=moment,
                interval_days=INTERVAL_LADDER_DAYS[0],
                repetitions=0,
                lapses=0,
                last_practised_at=moment,
                last_clean_at=None,
                last_outcome=outcome.outcome,
                last_session_id=session.id,
                created_at=moment,
                updated_at=moment,
            )
            db.add(state)
        step = ladder_step(
            outcome=outcome.outcome,
            repetitions=int(state.repetitions or 0),
            lapses=int(state.lapses or 0),
            now=moment,
        )
        state.repetitions = step.repetitions
        state.lapses = step.lapses
        state.interval_days = step.interval_days
        state.next_due_at = step.next_due_at
        state.last_practised_at = moment
        if outcome.outcome == "clean":
            state.last_clean_at = moment
        state.last_outcome = outcome.outcome
        state.last_session_id = session.id
        state.updated_at = moment
        states.append(state)
    db.flush()
    return states


def _language_of(chapter: Chapter) -> str:
    return str(chapter.language or "en").strip().lower() or "en"


def _normalise_scope(scope: str | None) -> str:
    value = str(scope or "mix").strip().lower()
    if value in ("all", ""):
        value = "mix"
    if value not in REVIEW_SCOPES:
        raise ValueError(f"unknown review scope: {scope!r}")
    return value


def due_candidates(
    db: Session,
    user: User,
    *,
    now: datetime,
    scope: str | None = None,
    scope_id: str | None = None,
) -> list[DueCandidate]:
    """Visible, published, chunked questions due at ``now``, most overdue first.

    Chunkless questions (no authored chunks) can never be covered, so they
    are excluded here even when a state row exists. Ordering is by
    ``next_due_at``, ``last_practised_at``, chapter sort order, then question
    number (question id only steadies exact ties).
    """
    resolved_scope = _normalise_scope(scope)
    if resolved_scope in ("subject", "chapter") and not scope_id:
        raise ValueError(f"review scope {resolved_scope!r} needs a scope_id")
    moment = _as_utc(now) or datetime.now(UTC)
    query = (
        select(QuestionReviewState, Question, Chapter, Subject)
        .join(Question, Question.id == QuestionReviewState.question_id)
        .join(Chapter, Chapter.id == Question.chapter_id)
        .join(Subject, Subject.id == Chapter.subject_id)
        .where(
            QuestionReviewState.student_id == user.id,
            Chapter.published.is_(True),
            access.content_clause(db, user),
        )
    )
    if resolved_scope == "subject":
        query = query.where(Chapter.subject_id == scope_id)
    elif resolved_scope == "chapter":
        query = query.where(Question.chapter_id == scope_id)
    candidates: list[DueCandidate] = []
    for state, question, chapter, subject in db.execute(query).all():
        if not chunk_labels(question):
            continue
        if _as_utc(state.next_due_at) is None or (_as_utc(state.next_due_at) or moment) > moment:
            continue
        candidates.append(DueCandidate(state=state, question=question, chapter=chapter, subject=subject))

    def order_key(candidate: DueCandidate):
        return (
            _as_utc(candidate.state.next_due_at) or moment,
            _as_utc(candidate.state.last_practised_at) or moment,
            int(candidate.chapter.sort_order or 0),
            int(candidate.question.number or 0),
            candidate.question.id,
        )

    candidates.sort(key=order_key)
    return candidates


def select_due_questions(
    db: Session,
    user: User,
    scope: str | None,
    scope_id: str | None,
    minutes: int,
    now: datetime,
) -> list[Question]:
    """One session set: most overdue first, one language, capped by minutes.

    The language partition is the language of the single most-overdue
    candidate after scope and chunkless filtering; later candidates in other
    languages wait for a later session.
    """
    if minutes not in REVIEW_MINUTE_CAPS:
        raise ValueError(f"review minutes must be one of {sorted(REVIEW_MINUTE_CAPS)}")
    candidates = due_candidates(db, user, now=now, scope=scope, scope_id=scope_id)
    if not candidates:
        return []
    language = _language_of(candidates[0].chapter)
    same_language = [c for c in candidates if _language_of(c.chapter) == language]
    cap = REVIEW_MINUTE_CAPS[minutes]
    return [candidate.question for candidate in same_language[:cap]]


def enrich_session_summary(
    db: Session,
    session: LearningSession,
    questions: list[Question],
    summary: dict,
) -> dict:
    """Add words said, subject names and per-question provenance to a summary.

    Additive only: existing keys and chapter-session rows are unchanged
    apart from the new per-question fields. Subject names keep the order
    the questions appear in the snapshot.
    """
    rows_by_question = {
        str(row.get("question_id")): row for row in summary.get("questions", [])
    }
    chapter_cache: dict[str, tuple[str, str]] = {}
    subject_names: list[str] = []
    for question in questions:
        if question.chapter_id not in chapter_cache:
            chapter = db.get(Chapter, question.chapter_id)
            if chapter is None:
                chapter_cache[question.chapter_id] = ("", "")
            else:
                subject = db.get(Subject, chapter.subject_id)
                chapter_cache[question.chapter_id] = (
                    chapter.title or "",
                    (subject.name if subject else "") or "",
                )
        chapter_title, subject_name = chapter_cache[question.chapter_id]
        row = rows_by_question.get(question.id)
        if row is not None:
            row["chapter_id"] = question.chapter_id
            row["chapter_title"] = chapter_title
            row["subject_name"] = subject_name
        if subject_name and subject_name not in subject_names:
            subject_names.append(subject_name)
    summary["subject_names"] = subject_names
    texts = db.scalars(
        select(Turn.text).where(
            Turn.session_id == session.id,
            Turn.speaker == "student",
        )
    ).all()
    summary["words_said"] = sum(count_words(text) for text in texts)
    return summary


__all__ = [
    "INTERVAL_LADDER_DAYS",
    "OUTCOMES",
    "REVIEW_MINUTE_CAPS",
    "REVIEW_SCOPES",
    "DueCandidate",
    "LadderStep",
    "ReviewOutcome",
    "classify_outcome",
    "due_candidates",
    "enrich_session_summary",
    "interval_for_repetitions",
    "ladder_step",
    "outcomes_for_session",
    "select_due_questions",
    "upsert_review_states",
]
