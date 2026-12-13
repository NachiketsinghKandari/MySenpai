"""Teacher reads of review sessions: filtered visibility, bulk-built.

A review session is visible to a teacher when the student is actively
enrolled with her AND at least one snapshot question belongs to one of her
chapters (``Chapter.teacher_id`` — filtered by chapter ownership only,
never by subject). Her list and detail views then see ONLY her questions:
progress, transcript turns and the summary are filtered to that set, and
the counts (completed/total) are computed on the filtered set, so X-of-Y
never mixes another teacher's questions into her numbers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from .api_schemas import TeacherSessionSummary, TeacherTurnOut
from .api_serializers import canonical_audio_rows
from .core import authorization as access
from .database_models import (
    Chapter,
    Classroom,
    Enrollment,
    LearningSession,
    Question,
    QuestionProgress,
    SessionAudio,
    Subject,
    Turn,
    User,
)
from .time_utils import to_local
from .tutor.language.registry import prompt_text


@dataclass
class FilteredReview:
    """One teacher's slice of one review session."""

    question_ids: list[str] = field(default_factory=list)
    subject_names: list[str] = field(default_factory=list)
    completed: int = 0
    total: int = 0


def _is_review(session: LearningSession) -> bool:
    return (getattr(session, "kind", None) or "chapter") == "review"


def filtered_reviews(
    db: Session, teacher_id: str | None, sessions: list[LearningSession]
) -> dict[str, FilteredReview]:
    """Per-session filtered slices for every review session in ``sessions``."""
    by_id = {session.id: session for session in sessions if _is_review(session)}
    if not teacher_id or not by_id:
        return {}
    nulls_last = case((QuestionProgress.position.is_(None), 1), else_=0)
    rows = db.execute(
        select(
            QuestionProgress.session_id,
            QuestionProgress.question_id,
            QuestionProgress.complete,
            Subject.name,
        )
        .join(Question, Question.id == QuestionProgress.question_id)
        .join(Chapter, Chapter.id == Question.chapter_id)
        .join(Subject, Subject.id == Chapter.subject_id)
        .where(
            QuestionProgress.session_id.in_(by_id),
            Chapter.teacher_id == teacher_id,
        )
        .order_by(
            QuestionProgress.session_id,
            nulls_last,
            QuestionProgress.position,
            Question.number,
            Question.id,
        )
    ).all()
    out: dict[str, FilteredReview] = {}
    complete_flags: dict[str, int] = {}
    for session_id, question_id, complete, subject_name in rows:
        view = out.setdefault(session_id, FilteredReview())
        view.question_ids.append(question_id)
        if subject_name and subject_name not in view.subject_names:
            view.subject_names.append(subject_name)
        if complete:
            complete_flags[session_id] = complete_flags.get(session_id, 0) + 1
    for session_id, view in out.items():
        view.total = len(view.question_ids)
        summary = by_id[session_id].summary
        if isinstance(summary, dict) and isinstance(summary.get("questions"), list):
            by_question = {
                str(row.get("question_id")): bool(row.get("complete"))
                for row in summary["questions"]
                if isinstance(row, dict)
            }
            view.completed = sum(
                1 for qid in view.question_ids if by_question.get(qid)
            )
        else:
            view.completed = complete_flags.get(session_id, 0)
    return out


def sessions_for_teacher(
    db: Session,
    *,
    chapter_ids: list[str],
    teacher_id: str | None = None,
    student_ids: list[str] | None = None,
    classroom_id: str | None = None,
) -> list[LearningSession]:
    """Teacher-visible sessions, newest first (chapter rows plus her reviews).

    Chapter rows keep the historical rule (session chapter owned, optional
    student/classroom filters). Review rows join when the student passes
    the same student filter — or, for one class, is actively enrolled in
    that class — and the filtered slice above is non-empty.
    """
    if not chapter_ids:
        return []
    if student_ids is not None and not student_ids:
        return []
    query = select(LearningSession).where(LearningSession.chapter_id.in_(chapter_ids))
    if student_ids is not None:
        query = query.where(LearningSession.student_id.in_(student_ids))
    if classroom_id is not None:
        query = query.where(LearningSession.classroom_id == classroom_id)
    sessions = list(db.scalars(query).all())
    if teacher_id:
        review_query = select(LearningSession).where(LearningSession.kind == "review")
        if student_ids is not None:
            review_query = review_query.where(
                LearningSession.student_id.in_(student_ids)
            )
        if classroom_id is not None:
            enrolled = list(
                db.scalars(
                    select(Enrollment.student_id).distinct().where(
                        Enrollment.classroom_id == classroom_id,
                        Enrollment.status == "active",
                    )
                ).all()
            )
            if not enrolled:
                review_query = review_query.where(LearningSession.id == "")
            else:
                review_query = review_query.where(
                    LearningSession.student_id.in_(enrolled)
                )
        candidates = list(db.scalars(review_query).all())
        visible = filtered_reviews(db, teacher_id, candidates)
        seen = {session.id for session in sessions}
        sessions.extend(
            session
            for session in candidates
            if session.id not in seen and visible.get(session.id)
            and visible[session.id].total > 0
        )
    sessions.sort(key=lambda s: s.started_at, reverse=True)
    return sessions


def filtered_turn_counts(
    db: Session, filtered: dict[str, FilteredReview]
) -> dict[str, int]:
    """Turn counts on each teacher's filtered questions only."""
    if not filtered:
        return {}
    counts: dict[str, int] = {}
    for session_id, question_id in db.execute(
        select(Turn.session_id, Turn.question_id).where(
            Turn.session_id.in_(filtered),
            Turn.question_id.in_(
                {qid for view in filtered.values() for qid in view.question_ids}
            ),
        )
    ).all():
        view = filtered.get(session_id)
        if view is not None and question_id in view.question_ids:
            counts[session_id] = counts.get(session_id, 0) + 1
    return counts


def _summary_counts(
    session: LearningSession,
) -> tuple[int, int, str | None]:
    summary = session.summary or {}
    completed = int(summary.get("completed_questions") or 0)
    total = int(summary.get("total_questions") or 0)
    headline = summary.get("headline") if isinstance(summary.get("headline"), str) else None
    return completed, total, headline


def _summary_row(
    session: LearningSession,
    *,
    student: User | None,
    chapter: Chapter | None,
    chapter_subject_name: str | None,
    classroom: Classroom | None,
    turn_count: int,
    audio_rows: list[SessionAudio],
    filtered: FilteredReview | None,
) -> TeacherSessionSummary:
    completed, total, headline = _summary_counts(session)
    canonical = canonical_audio_rows(audio_rows)
    summary = session.summary if isinstance(session.summary, dict) else {}
    if _is_review(session):
        if filtered is not None:
            completed, total = filtered.completed, filtered.total
        subject_names = (
            list(filtered.subject_names)
            if filtered is not None
            else [str(name) for name in (summary.get("subject_names") or [])]
        )
        chapter_id, chapter_title = None, None
    else:
        subject_names = [chapter_subject_name] if chapter_subject_name else []
        chapter_id = session.chapter_id
        chapter_title = chapter.title if chapter else "Chapter"
    return TeacherSessionSummary(
        session_id=session.id,
        student_id=session.student_id,
        student_name=student.name if student else "Student",
        student_avatar_tone=student.avatar_tone if student else "teal",
        classroom_id=session.classroom_id,
        classroom_name=classroom.name if classroom else None,
        chapter_id=chapter_id,
        chapter_title=chapter_title,
        kind=getattr(session, "kind", None) or "chapter",
        review_scope=getattr(session, "review_scope", None) if _is_review(session) else None,
        subject_names=subject_names,
        status=session.status,
        started_at=to_local(session.started_at) or session.started_at,
        completed_at=to_local(session.completed_at),
        completed_questions=completed,
        total_questions=total,
        headline=headline,
        xp_earned=session.xp_earned,
        turn_count=turn_count,
        audio_segments=len(canonical),
        has_audio=bool(canonical),
        duration_ms=sum(int(row.duration_ms or 0) for row in canonical),
    )


def _bulk_maps(db: Session, sessions: list[LearningSession]):
    """Students/chapters/classrooms/subjects/counts/audio for a summary list."""
    session_ids = [session.id for session in sessions]
    student_ids = {session.student_id for session in sessions}
    chapter_ids = {s.chapter_id for s in sessions if s.chapter_id}
    class_ids = {s.classroom_id for s in sessions if s.classroom_id}
    students = {
        row.id: row
        for row in db.scalars(select(User).where(User.id.in_(student_ids))).all()
    }
    chapters = (
        {
            row.id: row
            for row in db.scalars(
                select(Chapter).where(Chapter.id.in_(chapter_ids))
            ).all()
        }
        if chapter_ids
        else {}
    )
    classrooms = (
        {
            row.id: row
            for row in db.scalars(
                select(Classroom).where(Classroom.id.in_(class_ids))
            ).all()
        }
        if class_ids
        else {}
    )
    subject_ids = {chapter.subject_id for chapter in chapters.values()}
    subjects = (
        {
            row.id: row
            for row in db.scalars(
                select(Subject).where(Subject.id.in_(subject_ids))
            ).all()
        }
        if subject_ids
        else {}
    )
    turn_counts = dict(
        db.execute(
            select(Turn.session_id, func.count(Turn.id))
            .where(Turn.session_id.in_(session_ids))
            .group_by(Turn.session_id)
        ).all()
    )
    audio_by_session: dict[str, list[SessionAudio]] = {}
    for row in db.scalars(
        select(SessionAudio).where(
            SessionAudio.session_id.in_(session_ids),
            SessionAudio.status == "stored",
        )
    ).all():
        audio_by_session.setdefault(row.session_id, []).append(row)
    return students, chapters, classrooms, subjects, turn_counts, audio_by_session


def build_session_summaries(
    db: Session,
    sessions: list[LearningSession],
    teacher_id: str | None = None,
) -> list[TeacherSessionSummary]:
    """Bulk-built teacher summaries; review counts come from the filter."""
    if not sessions:
        return []
    students, chapters, classrooms, subjects, turn_counts, audio = _bulk_maps(db, sessions)
    filtered = filtered_reviews(db, teacher_id, sessions)
    filtered_turns = filtered_turn_counts(db, filtered)
    out: list[TeacherSessionSummary] = []
    for session in sessions:
        chapter = chapters.get(session.chapter_id) if session.chapter_id else None
        subject = subjects.get(chapter.subject_id) if chapter else None
        view = filtered.get(session.id)
        audio_rows = audio.get(session.id, [])
        if view is not None:
            audio_rows = [
                row for row in audio_rows if row.question_id in view.question_ids
            ]
            turn_count = filtered_turns.get(session.id, 0)
        else:
            turn_count = int(turn_counts.get(session.id, 0))
        out.append(
            _summary_row(
                session,
                student=students.get(session.student_id),
                chapter=chapter,
                chapter_subject_name=subject.name if subject else None,
                classroom=classrooms.get(session.classroom_id or ""),
                turn_count=turn_count,
                audio_rows=audio_rows,
                filtered=view,
            )
        )
    return out


def filter_summary(
    summary: dict | None,
    own_question_ids: set[str],
    subject_names: list[str],
    words_said: int,
) -> dict | None:
    """A review summary cut down to one teacher's questions.

    Counts, strengths and grow are recomputed on the filtered rows; the
    stored headline is replaced with the same wording build_summary uses
    for the filtered completion ratio. ``words_said`` is counted by the
    caller from the filtered student turns only.
    """
    if not isinstance(summary, dict):
        return None
    rows = [
        dict(row)
        for row in (summary.get("questions") or [])
        if isinstance(row, dict) and str(row.get("question_id")) in own_question_ids
    ]
    completed = sum(1 for row in rows if row.get("complete"))
    strengths: list[str] = []
    grow: list[str] = []
    for row in rows:
        for label in row.get("landed") or []:
            if label not in strengths:
                strengths.append(str(label))
        for label in row.get("missing") or []:
            if label not in grow:
                grow.append(str(label))
    if rows and completed == len(rows):
        headline = "You recited the whole chapter."
    elif completed:
        headline = "You built a strong start."
    else:
        headline = "You made a start — that counts."
    return {
        **summary,
        "headline": headline,
        "next_step": _filtered_next_step(rows, grow),
        "completed_questions": completed,
        "total_questions": len(rows),
        "strengths": strengths,
        "grow": grow,
        "questions": rows,
        "subject_names": list(subject_names),
        "words_said": words_said,
    }


def _filtered_next_step(rows: list[dict], grow: list[str]) -> str:
    """Next step rebuilt from filtered rows only.

    The stored next_step names the first missing point of the whole review,
    which may be another teacher's point (Greptile P1 on PR #16). Display
    text comes from the row's own chunk text, as build_summary maps it.
    """
    if not grow:
        return "Try one more round and explain each answer on your own."
    spoken = grow[0]
    for row in rows:
        for chunk in row.get("chunks") or []:
            if isinstance(chunk, dict) and str(chunk.get("label", "")) == grow[0]:
                return f"Practise this point first: {chunk.get('text') or spoken}."
    return f"Practise this point first: {spoken}."


def build_teacher_turns(
    db: Session,
    session: LearningSession,
    own_ids: set[str] | None,
    started: datetime,
) -> list[TeacherTurnOut]:
    """Transcript turns for the teacher detail, filtered for review sets.

    Pause timing still advances over filtered-out turns (it is elapsed
    time, not content); their text, prompts and speakers never appear.
    """
    turns: list[TeacherTurnOut] = []
    previous_at: datetime | None = None
    for row in db.scalars(
        select(Turn)
        .where(Turn.session_id == session.id)
        .order_by(Turn.created_at, Turn.id)
    ).all():
        at = to_local(row.created_at)
        pause_ms = (
            max(0, int((at - previous_at).total_seconds() * 1000))
            if at and previous_at
            else None
        )
        previous_at = at
        if own_ids is not None and row.question_id not in own_ids:
            continue
        question = db.get(Question, row.question_id) if row.question_id else None
        turns.append(
            TeacherTurnOut(
                id=row.id,
                speaker=row.speaker,
                kind=row.kind,
                text=row.text,
                question_id=row.question_id,
                question=prompt_text(question, session.language) if question else None,
                at=at,
                elapsed_s=(
                    max(0, int((at - started).total_seconds()))
                    if at and started
                    else None
                ),
                pause_before_ms=pause_ms,
            )
        )
    return turns


def own_question_ids(db: Session, teacher_id: str, session: LearningSession) -> set[str]:
    """Snapshot question ids belonging to this teacher (chapter-owned)."""
    return {q.id for q in access.teacher_review_questions(db, teacher_id, session)}
