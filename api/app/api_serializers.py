from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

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
    ReviewDueOut,
    SessionState,
    StudyQuestionOut,
    SubjectOut,
    UserOut,
)
from .core import authorization as access
from .database_models import (
    ActivityDay,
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
from .time_utils import local_now, to_local
from .review_store import due_counts_by_language, oldest_overdue_days
from .tutor.pedagogy.question_content import display_point, display_points
from .tutor.pedagogy.review_state import (
    REVIEW_CHAPTER_ID,
    pick_review_language as review_state_pick,
)
from .tutor.pedagogy.streak import StreakInfo, compute_streak
from .session_questions import session_questions


def review_chapter_summary(
    session: LearningSession, *, question_count: int
) -> ChapterSummary:
    """The chapter card a mixed review session reports as on the wire.

    A review set spans chapters, so no real chapter owns it. The reserved id
    (``review``) is what client links key on.
    """
    return ChapterSummary(
        id=REVIEW_CHAPTER_ID,
        title="Mixed review",
        summary="Questions from your chapters that are due for practice.",
        language=session.language or "en",
        emoji="",
        class_level="Mixed",
        subject_id="",
        question_count=question_count,
    )


def review_due_out(db: Session, user: User) -> ReviewDueOut:
    """The student's due summary, in the language their review would use."""
    filters = _visible_chapter_filters(db, user)
    counts = due_counts_by_language(db, user.id, *filters)
    language = review_state_pick(counts, user.primary_language)
    if not language:
        return ReviewDueOut(due_count=0, language="", overdue_days=0)
    return ReviewDueOut(
        due_count=counts[language],
        language=language,
        overdue_days=oldest_overdue_days(db, user.id, language, *filters),
    )


def streaks_by_user(
    db: Session, user_ids: list[str]
) -> dict[str, StreakInfo]:
    """Streaks for many users from one ``activity_days`` scan."""
    if not user_ids:
        return {}
    today = local_now().date()
    days_by_user: dict[str, list] = {user_id: [] for user_id in user_ids}
    rows = db.execute(
        select(ActivityDay.user_id, ActivityDay.local_date).where(
            ActivityDay.user_id.in_(user_ids)
        )
    ).all()
    for user_id, local_date in rows:
        if user_id in days_by_user and local_date is not None:
            days_by_user[user_id].append(local_date)
    return {
        user_id: compute_streak(days, today)
        for user_id, days in days_by_user.items()
    }


def user_out(db: Session, user: User) -> UserOut:
    """The user shape, with the streak computed from activity days."""
    streak = streaks_by_user(db, [user.id]).get(
        user.id, StreakInfo(streak_weeks=0, this_week_days=0)
    )
    return UserOut(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        avatar_tone=user.avatar_tone,
        class_level=user.class_level,
        primary_language=user.primary_language,
        streak_weeks=streak.streak_weeks,
        this_week_days=streak.this_week_days,
        xp=user.xp,
    )


def question_out(question: Question) -> QuestionOut:
    return QuestionOut.model_validate(question)


def study_question_out(question: Question) -> StudyQuestionOut:
    # A point is a slice of the authored answer, never the conceptual grader
    # key. The key stays internal so stored progress is not migrated.
    points = list(dict.fromkeys(point for point in display_points(question) if point))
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
        teacher_id=chapter.teacher_id,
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
            chunks.append(
                ProgressChunk(
                    label=label,
                    text=display_point(question, label),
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


def stored_audio(db: Session, session_id: str) -> list[SessionAudio]:
    """Stored recording rows for one session, oldest first."""
    return list(
        db.scalars(
            select(SessionAudio)
            .where(SessionAudio.session_id == session_id, SessionAudio.status == "stored")
            .order_by(SessionAudio.created_at.asc())
        ).all()
    )


def progress_rows(db: Session, session_id: str) -> list[QuestionProgress]:
    """One session's question progress, in question order.

    Review sessions keep their snapshot order in ``position``; chapter
    sessions leave it NULL and fall back to the authored question number.
    """
    return list(
        db.scalars(
            select(QuestionProgress)
            .join(Question, Question.id == QuestionProgress.question_id)
            .where(QuestionProgress.session_id == session_id)
            .order_by(func.coalesce(QuestionProgress.position, Question.number))
        ).all()
    )


def session_state(db: Session, session: LearningSession) -> SessionState:
    chapter = db.get(Chapter, session.chapter_id) if session.chapter_id else None
    if not chapter and session.kind != "review":
        raise ValueError("Session chapter is missing.")
    rows = progress_rows(db, session.id)
    audio_rows = stored_audio(db, session.id)
    audio_row = preferred_audio(audio_rows)
    questions = session_questions(db, session)
    question_by_id = {question.id: question for question in questions}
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
        chapter=(
            chapter_summary(db, chapter)
            if chapter
            else review_chapter_summary(session, question_count=len(questions))
        ),
        language=session.language,
        current_question_index=session.current_question_index,
        progress=[
            progress_out(row, question_by_id.get(row.question_id))
            for row in rows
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


def _review_recent(session: LearningSession) -> HomeRecentSession:
    """The recent-card row for a review session; its summary owns the count."""
    return HomeRecentSession(
        session_id=session.id,
        status=session.status,
        chapter=review_chapter_summary(
            session,
            question_count=int((session.summary or {}).get("total_questions") or 0),
        ),
        summary=session.summary,
        xp_earned=session.xp_earned,
        started_at=to_local(session.started_at) or session.started_at,
        completed_at=to_local(session.completed_at),
    )


def home_recent_sessions(
    db: Session, sessions: list[LearningSession]
) -> list[HomeRecentSession]:
    """Serialize the recent-session card with one chapter and one count query.

    The report page still uses ``session_state`` when it needs progress and
    audio. Home never renders those, so it must not pay for them.
    """
    if not sessions:
        return []
    chapter_ids = {session.chapter_id for session in sessions if session.chapter_id}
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
            # A review session has no single chapter; it still reports itself.
            if session.kind != "review":
                continue
            recent.append(_review_recent(session))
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


def _visible_chapter_filters(db: Session, user: User) -> list:
    # The app-language preference changes labels, not the chapter catalog.
    return [Chapter.published.is_(True), access.content_clause(db, user)]


def home_out(db: Session, user: User) -> HomeOut:
    classrooms = enrolled_classrooms(db, user)
    classroom = classrooms[0] if classrooms else None
    chapter_filters = _visible_chapter_filters(db, user)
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
                *chapter_filters,
            )
        )
    if not focus_chapter:
        focus_chapter = db.scalar(
            select(Chapter)
            .where(*chapter_filters)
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
            .where(*chapter_filters)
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
        user=user_out(db, user),
        classroom=classroom_out(classroom) if classroom else None,
        classrooms=home_classrooms,
        subjects=[subject_out(subject) for subject in subjects],
        focus=focus,
        chapters=chapters,
        recent_sessions=home_recent_sessions(db, recent),
    )
