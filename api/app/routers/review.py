"""SR1 due picker data (spaced review reads, students only)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException

from app.tutor.pedagogy.review_state import (
    REVIEW_MINUTE_CAPS,
    due_candidates,
    select_due_questions,
)

from ..api_schemas import ReviewDueChapter, ReviewDueOut, ReviewDueSubject
from ..dependencies import CurrentUser, DbSession

router = APIRouter(prefix="/api/review", tags=["review"])


def _candidate_language(candidate) -> str:
    return str(candidate.chapter.language or "en").strip().lower() or "en"


def _selectable_counts(candidates) -> tuple[int, dict[str, int]]:
    """(mix, per-subject) due counts in each scope's session language.

    Candidates arrive most-overdue first; a scope's session takes only the
    language of its own most-overdue candidate, so the picker promises
    session sizes from that partition, never from all-language due counts.
    """
    if not candidates:
        return 0, {}
    mix_language = _candidate_language(candidates[0])
    mix = sum(1 for c in candidates if _candidate_language(c) == mix_language)
    subject_language: dict[str, str] = {}
    for candidate in candidates:
        subject_language.setdefault(candidate.subject.id, _candidate_language(candidate))
    per_subject = {
        sid: sum(
            1
            for c in candidates
            if c.subject.id == sid and _candidate_language(c) == language
        )
        for sid, language in subject_language.items()
    }
    return mix, per_subject


def _due_breakdown(candidates, subject_selectable_counts):
    """Sorted subject/chapter picker rows plus question→subject names."""
    subject_counts: dict[str, int] = {}
    subject_info: dict[str, tuple[str, int]] = {}
    chapter_counts: dict[str, int] = {}
    chapter_info: dict[str, tuple[str, str, str, str, int]] = {}
    subject_by_question: dict[str, str] = {}
    for candidate in candidates:
        subject = candidate.subject
        chapter = candidate.chapter
        subject_counts[subject.id] = subject_counts.get(subject.id, 0) + 1
        subject_info[subject.id] = (subject.name, int(subject.sort_order or 0))
        chapter_counts[chapter.id] = chapter_counts.get(chapter.id, 0) + 1
        chapter_info[chapter.id] = (
            chapter.title or "",
            subject.id,
            subject.name,
            str(chapter.language or "en"),
            int(chapter.sort_order or 0),
        )
        subject_by_question[candidate.question.id] = subject.name
    subjects = [
        ReviewDueSubject(
            subject_id=sid,
            name=info[0],
            due_count=subject_counts[sid],
            selectable_count=subject_selectable_counts.get(sid, 0),
        )
        for sid, info in sorted(
            subject_info.items(), key=lambda item: (item[1][1], item[1][0], item[0])
        )
    ]
    chapters = [
        ReviewDueChapter(
            chapter_id=cid,
            title=info[0],
            subject_id=info[1],
            subject_name=info[2],
            language=info[3].strip().lower() or "en",
            due_count=chapter_counts[cid],
        )
        for cid, info in sorted(
            chapter_info.items(), key=lambda item: (item[1][4], item[1][0], item[0])
        )
    ]
    return subjects, chapters, subject_by_question


@router.get("/due", response_model=ReviewDueOut)
def due_questions(user: CurrentUser, db: DbSession) -> ReviewDueOut:
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Spaced review is for students.")
    now = datetime.now(UTC)
    candidates = due_candidates(db, user, now=now)
    mix_selectable, subject_selectable_counts = _selectable_counts(candidates)
    subjects, chapters, subject_by_question = _due_breakdown(
        candidates, subject_selectable_counts
    )

    mix_names: list[str] = []
    for question in select_due_questions(db, user, "mix", None, 5, now):
        name = subject_by_question.get(question.id, "")
        if name and name not in mix_names:
            mix_names.append(name)

    return ReviewDueOut(
        total_due=len(candidates),
        selectable_count=mix_selectable,
        question_caps={str(minutes): cap for minutes, cap in REVIEW_MINUTE_CAPS.items()},
        mix_subject_names=mix_names,
        subjects=subjects,
        chapters=chapters,
    )
