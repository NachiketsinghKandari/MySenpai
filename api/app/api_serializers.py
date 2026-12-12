from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .database_models import (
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
from .api_schemas import (
    AssignmentOut,
    AudioOut,
    ChapterSummary,
    ClassroomOut,
    HomeChapter,
    HomeClassroom,
    HomeOut,
    HomeRecentSession,
    ProgressChunk,
    ProgressOut,
    QuestionOut,
    SessionState,
    StudyQuestionOut,
    SubjectOut,
    UserOut,
)
from .core import authorization as access
from .time_utils import to_local


def question_out(question: Question) -> QuestionOut:
    return QuestionOut.model_validate(question)


def study_question_out(question: Question) -> StudyQuestionOut:
    points: list[str] = []
    for chunk in question.recall_chunks or []:
        # Show the grader's point label, not the correction copy. ``spoken`` is
        # the short phrase the tutor uses mid-turn; the reading screen must show
        # the point the child is actually being assessed on.
        point = str(chunk.get("label") or chunk.get("spoken") or "").strip()
        if point and point not in points:
            points.append(point)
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


def chapter_summary(
    db: Session,
    chapter: Chapter,
    *,
    question_count: int | None = None,
) -> ChapterSummary:
    count = (
        question_count
        if question_count is not None
        else db.scalar(
            select(func.count(Question.id)).where(Question.chapter_id == chapter.id)
        )
        or 0
    )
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


def progress_out(
    progress: QuestionProgress, question: Question | None = None
) -> ProgressOut:
    landed = list(progress.landed_labels or [])
    states = dict(progress.chunk_states or {})
    chunks: list[ProgressChunk] = []
    if question is not None:
        for chunk in question.recall_chunks or []:
            if not isinstance(chunk, dict):
                continue
            label = str(chunk.get("label", "") or "").strip()
            if not label:
                continue
            spoken = str(chunk.get("spoken") or label).strip()
            group = str(chunk.get("group", "") or "").strip()
            if group and group.casefold() not in spoken.casefold():
                spoken = f"{group}: {spoken}"
            chunks.append(
                ProgressChunk(
                    label=label,
                    text=spoken,
                    state=(
                        "correct"
                        if label in landed
                        else str(states.get(label) or "missing")
                    ),
                )
            )
    return ProgressOut(
        question_id=progress.question_id,
        stage=progress.stage,
        attempts=progress.attempts,
        landed=landed,
        missing=list(progress.missing_labels or []),
        chunks=chunks,
        complete=progress.complete,
    )


def audio_track(row: SessionAudio) -> str:
    return row.track or (
        "assistant" if row.object_key.endswith("-assistant.wav") else "mic"
    )


def audio_label(row: SessionAudio) -> str:
    track = audio_track(row)
    if track == "mix" and row.question_number:
        return f"Question {row.question_number}"
    return "Tara only" if track == "assistant" else "Full session"


def canonical_audio_rows(rows: list[SessionAudio]) -> list[SessionAudio]:
    """Prefer one mixed recording per question over the legacy tracks.

    A new session stores a mix, a microphone track and an assistant track.
    Counting all three would triple the duration and show every question
    twice in the teacher's player.
    """
    mixes = sorted(
        (row for row in rows if audio_track(row) == "mix" and row.question_number),
        key=lambda row: (row.question_number or 0, row.created_at),
    )
    if mixes:
        return mixes
    assistant = [row for row in rows if audio_track(row) == "assistant"]
    return assistant or rows


def preferred_audio(rows: list[SessionAudio]) -> SessionAudio | None:
    """Pick one recording for the legacy single-audio field."""
    mixes = sorted(
        (row for row in rows if audio_track(row) == "mix" and row.question_number),
        key=lambda row: row.question_number or 0,
    )
    if mixes:
        return mixes[0]
    assistant = [row for row in rows if audio_track(row) == "assistant"]
    if assistant:
        return assistant[-1]
    return rows[-1] if rows else None


def _audio_out(session: LearningSession, row: SessionAudio) -> AudioOut:
    return AudioOut(
        id=row.id,
        status=row.status,
        duration_ms=row.duration_ms,
        byte_size=row.byte_size,
        content_type=row.content_type,
        track=audio_track(row),
        question_id=row.question_id,
        question_number=row.question_number,
        label=audio_label(row),
        url=f"/api/sessions/{session.id}/audio/{row.id}",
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
    audio_rows = list(
        db.scalars(
            select(SessionAudio)
            .where(SessionAudio.session_id == session.id, SessionAudio.status == "stored")
            .order_by(SessionAudio.created_at.asc())
        ).all()
    )
    audio_row = preferred_audio(audio_rows)
    question_by_id = {
        question.id: question
        for question in db.scalars(
            select(Question).where(Question.chapter_id == session.chapter_id)
        ).all()
    }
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
        progress=[
            progress_out(row, question_by_id.get(row.question_id))
            for row in progress_rows
        ],
        summary=session.summary,
        xp_earned=session.xp_earned,
        audio=_audio_out(session, audio_row) if audio_row else None,
        audio_segments=[_audio_out(session, row) for row in segments],
        started_at=to_local(session.started_at) or session.started_at,
        completed_at=to_local(session.completed_at),
        cost=session.cost,
    )


def enrolled_classrooms(db: Session, user: User) -> list[Classroom]:
    """Every class the student is actively in, oldest enrollment first."""
    return list(
        db.scalars(
            select(Classroom)
            .join(Enrollment, Enrollment.classroom_id == Classroom.id)
            .where(Enrollment.student_id == user.id, Enrollment.status == "active")
            .order_by(Enrollment.created_at)
        ).all()
    )


def current_classroom(db: Session, user: User) -> Classroom | None:
    rooms = enrolled_classrooms(db, user)
    return rooms[0] if rooms else None


def active_assignments(
    db: Session, classrooms: list[Classroom]
) -> list[Assignment]:
    if not classrooms:
        return []
    return list(
        db.scalars(
            select(Assignment)
            .where(
                Assignment.classroom_id.in_(
                    [classroom.id for classroom in classrooms]
                ),
                Assignment.active.is_(True),
            )
            .order_by(Assignment.created_at.desc())
        ).all()
    )


def active_assignment(db: Session, classroom: Classroom | None) -> Assignment | None:
    if not classroom:
        return None
    return db.scalar(
        select(Assignment)
        .where(Assignment.classroom_id == classroom.id, Assignment.active.is_(True))
        .order_by(Assignment.created_at.desc())
    )


def assignment_for_chapter(
    db: Session, user: User, chapter_id: str
) -> Assignment | None:
    """The active assignment for a chapter in any of the student's classes."""
    for classroom in enrolled_classrooms(db, user):
        assignment = db.scalar(
            select(Assignment).where(
                Assignment.classroom_id == classroom.id,
                Assignment.chapter_id == chapter_id,
                Assignment.active.is_(True),
            )
        )
        if assignment:
            return assignment
    return None


def home_recent_sessions(
    db: Session, sessions: list[LearningSession]
) -> list[HomeRecentSession]:
    """Serialize the recent-session card with one chapter and one count query.

    The report page still uses ``session_state`` when it needs progress and
    audio. Home never renders those, so it must not pay for them.
    """
    if not sessions:
        return []
    chapter_ids = {session.chapter_id for session in sessions}
    chapters = {
        chapter.id: chapter
        for chapter in db.scalars(
            select(Chapter).where(Chapter.id.in_(chapter_ids))
        ).all()
    }
    counts = dict(
        db.execute(
            select(Question.chapter_id, func.count(Question.id))
            .where(Question.chapter_id.in_(chapter_ids))
            .group_by(Question.chapter_id)
        ).all()
    )
    recent: list[HomeRecentSession] = []
    for session in sessions:
        chapter = chapters.get(session.chapter_id)
        if chapter is None:
            continue
        recent.append(
            HomeRecentSession(
                session_id=session.id,
                status=session.status,
                chapter=chapter_summary(
                    db, chapter, question_count=counts.get(chapter.id, 0)
                ),
                summary=session.summary,
                xp_earned=session.xp_earned,
                started_at=to_local(session.started_at) or session.started_at,
                completed_at=to_local(session.completed_at),
            )
        )
    return recent


def home_out(db: Session, user: User) -> HomeOut:
    classrooms = enrolled_classrooms(db, user)
    classroom = classrooms[0] if classrooms else None
    subjects = db.scalars(select(Subject).order_by(Subject.sort_order, Subject.name)).all()

    # The newest assignment across every class the student is in decides the
    # focus; each chapter keeps its own assignment, not just the focus one.
    assignments = active_assignments(db, classrooms)
    assignment_by_chapter: dict[str, Assignment] = {}
    for item in assignments:
        assignment_by_chapter.setdefault(item.chapter_id, item)

    focus_assignment = assignments[0] if assignments else None
    focus_chapter: Chapter | None = None
    if focus_assignment:
        focus_chapter = db.scalar(
            select(Chapter).where(
                Chapter.id == focus_assignment.chapter_id,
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
            assignment=(
                assignment_out(assignment_by_chapter[focus_chapter.id])
                if focus_chapter.id in assignment_by_chapter
                else None
            ),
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

    chapter_rows = list(
        db.scalars(
            select(Chapter)
            .where(Chapter.published.is_(True), access.content_clause(db, user))
            .order_by(Chapter.sort_order, Chapter.title)
        ).all()
    )
    chapter_ids = [chapter.id for chapter in chapter_rows]
    question_counts = (
        dict(
            db.execute(
                select(Question.chapter_id, func.count(Question.id))
                .where(Question.chapter_id.in_(chapter_ids))
                .group_by(Question.chapter_id)
            ).all()
        )
        if chapter_ids
        else {}
    )
    subject_ids = {chapter.subject_id for chapter in chapter_rows}
    chapter_subjects = (
        {
            subject.id: subject
            for subject in db.scalars(
                select(Subject).where(Subject.id.in_(subject_ids))
            ).all()
        }
        if subject_ids
        else {}
    )

    chapters: list[HomeChapter] = []
    for chapter in chapter_rows:
        chapter_subject = chapter_subjects.get(chapter.subject_id)
        if not chapter_subject:
            continue
        chapters.append(
            HomeChapter(
                chapter=chapter_summary(
                    db,
                    chapter,
                    question_count=question_counts.get(chapter.id, 0),
                ),
                subject=subject_out(chapter_subject),
                assignment=(
                    assignment_out(assignment_by_chapter[chapter.id])
                    if chapter.id in assignment_by_chapter
                    else None
                ),
                active_session_id=active_by_chapter.get(chapter.id),
            )
        )

    teacher_ids = {room.teacher_id for room in classrooms}
    teachers = (
        {
            teacher.id: teacher
            for teacher in db.scalars(
                select(User).where(User.id.in_(teacher_ids))
            ).all()
        }
        if teacher_ids
        else {}
    )
    home_classrooms: list[HomeClassroom] = []
    for room in classrooms:
        teacher = teachers.get(room.teacher_id)
        home_classrooms.append(
            HomeClassroom(
                id=room.id,
                name=room.name,
                class_level=room.class_level,
                subject=room.subject,
                teacher_id=room.teacher_id,
                teacher_name=teacher.name if teacher else "Teacher",
            )
        )

    return HomeOut(
        user=UserOut.model_validate(user),
        classroom=classroom_out(classroom) if classroom else None,
        classrooms=home_classrooms,
        subjects=[subject_out(subject) for subject in subjects],
        focus=focus,
        chapters=chapters,
        recent_sessions=home_recent_sessions(db, recent),
    )
