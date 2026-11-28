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
    SubjectOut,
    UserOut,
)


def question_out(question: Question) -> QuestionOut:
    return QuestionOut.model_validate(question)


def chapter_summary(db: Session, chapter: Chapter) -> ChapterSummary:
    count = db.scalar(select(func.count(Question.id)).where(Question.chapter_id == chapter.id)) or 0
    return ChapterSummary(
        id=chapter.id,
        title=chapter.title,
        summary=chapter.summary,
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
    return AssignmentOut.model_validate(assignment)


def progress_out(progress: QuestionProgress) -> ProgressOut:
    return ProgressOut(
        question_id=progress.question_id,
        stage=progress.stage,
        attempts=progress.attempts,
        landed=list(progress.landed_labels or []),
        missing=list(progress.missing_labels or []),
        complete=progress.complete,
    )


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
    audio_row = db.scalar(
        select(SessionAudio)
        .where(SessionAudio.session_id == session.id, SessionAudio.status == "stored")
        .order_by(SessionAudio.created_at.desc())
        .limit(1)
    )
    audio = (
        AudioOut(
            status=audio_row.status,
            duration_ms=audio_row.duration_ms,
            byte_size=audio_row.byte_size,
            content_type=audio_row.content_type,
            url=f"/api/sessions/{session.id}/audio",
        )
        if audio_row
        else None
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
        audio=audio,
        started_at=session.started_at,
        completed_at=session.completed_at,
    )


def current_classroom(db: Session, user: User) -> Classroom | None:
    return db.scalar(
        select(Classroom)
        .join(Enrollment, Enrollment.classroom_id == Classroom.id)
        .where(Enrollment.student_id == user.id)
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
        focus_chapter = db.get(Chapter, assignment.chapter_id)
    if not focus_chapter:
        focus_chapter = db.scalar(
            select(Chapter).where(Chapter.published.is_(True)).order_by(Chapter.sort_order).limit(1)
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

    return HomeOut(
        user=UserOut.model_validate(user),
        classroom=classroom_out(classroom) if classroom else None,
        subjects=[subject_out(subject) for subject in subjects],
        focus=focus,
        recent_sessions=[session_state(db, session) for session in recent],
    )
