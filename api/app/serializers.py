from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import (
    Assignment,
    Chapter,
    Classroom,
    Enrollment,
    LearningSession,
    Question,
    QuestionProgress,
    SessionAudio,
    Subject,
    User,
)
from .schemas import (
    AssignmentOut,
    AudioOut,
    ChapterSummary,
    ClassroomOut,
    HomeChapter,
    HomeOut,
    ProgressOut,
    QuestionOut,
    SessionState,
    StudyQuestionOut,
    SubjectOut,
    UserOut,
)
from .services import access
from .timeutil import to_local


def question_out(question: Question) -> QuestionOut:
    return QuestionOut.model_validate(question)


def study_question_out(question: Question) -> StudyQuestionOut:
    points: list[str] = []
    for chunk in question.recall_chunks or []:
        spoken = str(chunk.get("spoken") or chunk.get("label") or "").strip()
        if spoken and spoken not in points:
            points.append(spoken)
    return StudyQuestionOut(
        id=question.id,
        number=question.number,
        prompt=question.prompt,
        prompt_hi=question.prompt_hi,
        prompt_hinglish=question.prompt_hinglish,
        prompt_mr=question.prompt_mr,
        answer=question.expected_answer or "",
        points=points,
    )


def chapter_summary(db: Session, chapter: Chapter) -> ChapterSummary:
    count = db.scalar(select(func.count(Question.id)).where(Question.chapter_id == chapter.id)) or 0
    return ChapterSummary(
        id=chapter.id,
        title=chapter.title,
        summary=chapter.summary,
        language=chapter.language or "en",
        emoji=chapter.emoji,
        class_level=chapter.class_level,
        subject_id=chapter.subject_id,
        ncert_ref=chapter.ncert_ref,
        question_count=count,
    )


def subject_out(subject: Subject) -> SubjectOut:
    return SubjectOut.model_validate(subject)


def classroom_out(classroom: Classroom) -> ClassroomOut:
    return ClassroomOut.model_validate(classroom)


def assignment_out(assignment: Assignment) -> AssignmentOut:
    out = AssignmentOut.model_validate(assignment)
    return out.model_copy(update={"due_at": to_local(out.due_at)})


def progress_out(progress: QuestionProgress) -> ProgressOut:
    return ProgressOut(
        question_id=progress.question_id,
        stage=progress.stage,
        attempts=progress.attempts,
        landed=list(progress.landed_labels or []),
        missing=list(progress.missing_labels or []),
        complete=progress.complete,
    )


def _audio_out(session: LearningSession, row: SessionAudio) -> AudioOut:
    track = row.track or (
        "assistant" if row.object_key.endswith("-assistant.wav") else "mic"
    )
    return AudioOut(
        id=row.id,
        status=row.status,
        duration_ms=row.duration_ms,
        byte_size=row.byte_size,
        content_type=row.content_type,
        track=track,
        question_id=row.question_id,
        question_number=row.question_number,
        label=(
            f"Question {row.question_number}"
            if row.question_number and track == "mix"
            else "Full session" if track == "mic" else "Tara only"
        ),
        url=f"/api/sessions/{session.id}/audio/{row.id}",
    )


def _preferred_audio(rows: list[SessionAudio]) -> SessionAudio | None:
    """Pick one recording for the legacy single-audio field.

    A per-question mix is the only recording that contains both voices, so it
    wins even when older session-level tracks exist.
    """
    mixes = [row for row in rows if (row.track or "") == "mix" and row.question_number]
    if mixes:
        return min(mixes, key=lambda row: row.question_number or 0)
    assistant = [row for row in rows if (row.track or "") == "assistant"]
    if assistant:
        return assistant[-1]
    return rows[-1] if rows else None


def session_state(db: Session, session: LearningSession) -> SessionState:
    chapter = db.get(Chapter, session.chapter_id)
    if not chapter:
        raise ValueError("Session chapter is missing.")
    progress_rows = db.scalars(
        select(QuestionProgress)
        .join(Question, Question.id == QuestionProgress.question_id)
        .where(QuestionProgress.session_id == session.id)
        .order_by(Question.number)
    ).all()
    audio_rows = list(
        db.scalars(
            select(SessionAudio)
            .where(SessionAudio.session_id == session.id, SessionAudio.status == "stored")
            .order_by(SessionAudio.created_at.asc())
        ).all()
    )
    audio_row = _preferred_audio(audio_rows)
    # Mixes first, in question order; then the continuous session tracks.
    segments = sorted(
        audio_rows,
        key=lambda row: (
            0 if (row.track or "") == "mix" else 1,
            row.question_number or 0,
            row.created_at,
        ),
    )
    return SessionState(
        session_id=session.id,
        status=session.status,
        chapter=chapter_summary(db, chapter),
        language=session.language,
        current_question_index=session.current_question_index,
        progress=[progress_out(row) for row in progress_rows],
        summary=session.summary,
        xp_earned=session.xp_earned,
        audio=_audio_out(session, audio_row) if audio_row else None,
        audio_segments=[_audio_out(session, row) for row in segments],
        started_at=to_local(session.started_at) or session.started_at,
        completed_at=to_local(session.completed_at),
    )


def current_classroom(db: Session, user: User) -> Classroom | None:
    return db.scalar(
        select(Classroom)
        .join(Enrollment, Enrollment.classroom_id == Classroom.id)
        .where(Enrollment.student_id == user.id, Enrollment.status == "active")
        .order_by(Enrollment.created_at)
    )


def active_assignment(db: Session, classroom: Classroom | None) -> Assignment | None:
    if not classroom:
        return None
    return db.scalar(
        select(Assignment)
        .where(Assignment.classroom_id == classroom.id, Assignment.active.is_(True))
        .order_by(Assignment.created_at.desc())
    )


def home_out(db: Session, user: User) -> HomeOut:
    classroom = current_classroom(db, user)
    subjects = db.scalars(select(Subject).order_by(Subject.sort_order, Subject.name)).all()
    assignment = active_assignment(db, classroom)

    focus_chapter: Chapter | None = None
    if assignment:
        focus_chapter = db.scalar(
            select(Chapter).where(
                Chapter.id == assignment.chapter_id,
                Chapter.published.is_(True),
                access.content_clause(db, user),
            )
        )
    if not focus_chapter:
        focus_chapter = db.scalar(
            select(Chapter)
            .where(Chapter.published.is_(True), access.content_clause(db, user))
            .order_by(Chapter.sort_order)
            .limit(1)
        )

    focus = None
    if focus_chapter:
        subject = db.get(Subject, focus_chapter.subject_id)
        active_session = db.scalar(
            select(LearningSession)
            .where(
                LearningSession.student_id == user.id,
                LearningSession.chapter_id == focus_chapter.id,
                LearningSession.status == "active",
            )
            .order_by(LearningSession.started_at.desc())
        )
        focus = HomeChapter(
            chapter=chapter_summary(db, focus_chapter),
            subject=subject_out(subject) if subject else SubjectOut(
                id="unknown",
                name="Subject",
                code="SUB",
                class_level=focus_chapter.class_level,
                is_language=False,
                configurable=True,
            ),
            assignment=assignment_out(assignment) if assignment and assignment.chapter_id == focus_chapter.id else None,
            active_session_id=active_session.id if active_session else None,
        )

    recent = db.scalars(
        select(LearningSession)
        .where(
            LearningSession.student_id == user.id,
            LearningSession.status == "completed",
        )
        .order_by(LearningSession.completed_at.desc())
        .limit(3)
    ).all()

    active_by_chapter: dict[str, str] = {}
    for active in db.scalars(
        select(LearningSession)
        .where(
            LearningSession.student_id == user.id,
            LearningSession.status == "active",
        )
        .order_by(LearningSession.started_at.desc())
    ).all():
        active_by_chapter.setdefault(active.chapter_id, active.id)

    chapters: list[HomeChapter] = []
    for chapter in db.scalars(
        select(Chapter)
        .where(Chapter.published.is_(True), access.content_clause(db, user))
        .order_by(Chapter.sort_order, Chapter.title)
    ).all():
        chapter_subject = db.get(Subject, chapter.subject_id)
        if not chapter_subject:
            continue
        chapters.append(
            HomeChapter(
                chapter=chapter_summary(db, chapter),
                subject=subject_out(chapter_subject),
                assignment=(
                    assignment_out(assignment)
                    if assignment and assignment.chapter_id == chapter.id
                    else None
                ),
                active_session_id=active_by_chapter.get(chapter.id),
            )
        )

    return HomeOut(
        user=UserOut.model_validate(user),
        classroom=classroom_out(classroom) if classroom else None,
        subjects=[subject_out(subject) for subject in subjects],
        focus=focus,
        chapters=chapters,
        recent_sessions=[session_state(db, session) for session in recent],
    )
