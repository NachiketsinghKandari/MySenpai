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
    QuestionReviewState,
    SessionAudio,
    Subject,
    User,
)
from .session_questions import (
    ordered_progress_rows,
    ordered_session_questions,
    question_sources,
    review_state_map,
    snapshot_chapters,
)
from .time_utils import local_now, to_local
from .tutor.pedagogy.question_content import display_point, display_points
from .tutor.pedagogy.streak import StreakInfo, compute_streak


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


def question_out(
    question: Question,
    db: Session | None = None,
    *,
    source: dict | None = None,
) -> QuestionOut:
    """Question payload; session callers pass `source` (chapter/subject)."""
    out = QuestionOut.model_validate(question)
    if source is None and db is not None:
        source = question_sources(db, [question]).get(question.id)
    if source:
        out = out.model_copy(update={**source, "chapter_id": source.get("chapter_id")})
    elif db is None:
        # Outside a session the provenance titles are not read from the DB.
        out = out.model_copy(update={"chapter_id": None})
    return out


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
    progress: QuestionProgress,
    question: Question | None = None,
    *,
    review_state: QuestionReviewState | None = None,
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
        review_last_practised_at=(
            to_local(review_state.last_practised_at) if review_state else None
        ),
        review_repetitions=(
            int(review_state.repetitions or 0) if review_state else None
        ),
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
    """One session's question progress, in session order."""
    return ordered_progress_rows(db, session_id)


def session_chapter_payloads(
    db: Session, session: LearningSession, questions: list[Question]
) -> tuple[ChapterSummary | None, list[ChapterSummary]]:
    """(chapter, chapters) for one session snapshot.

    A chapter session always names its chapter. A review session names a
    chapter only when the snapshot spans exactly one; `chapters` lists the
    distinct snapshot chapters in first-appearance order either way.
    """
    payloads = [
        chapter_summary(db, chapter)
        for chapter in snapshot_chapters(db, questions)
    ]
    if getattr(session, "chapter_id", None):
        chapter = db.get(Chapter, session.chapter_id)
        chapter_payload = chapter_summary(db, chapter) if chapter else None
        if not payloads and chapter_payload is not None:
            payloads = [chapter_payload]
        return chapter_payload, payloads
    return (payloads[0] if len(payloads) == 1 else None), payloads


def ready_event(
    db: Session,
    session: LearningSession,
    questions: list[Question],
    voice_provider: str,
    stt_provider: str,
) -> dict:
    """The WS `ready` frame: chapter null on a multi-chapter review set."""
    chapter_payload, chapters_payload = session_chapter_payloads(db, session, questions)

    def dump(payload: ChapterSummary | None) -> dict | None:
        return payload.model_dump(mode="json") if payload else None

    return {
        "type": "ready",
        "session_id": session.id,
        "chapter": dump(chapter_payload),
        "chapters": [dump(payload) for payload in chapters_payload],
        "kind": getattr(session, "kind", None) or "chapter",
        "review_scope": getattr(session, "review_scope", None),
        "review_scope_id": getattr(session, "review_scope_id", None),
        "minutes": getattr(session, "review_minutes", None),
        "language": session.language,
        "voice_provider": voice_provider,
        "stt_provider": stt_provider,
        "total": len(questions),
    }


def session_state(db: Session, session: LearningSession) -> SessionState:
    if getattr(session, "chapter_id", None) and not db.get(
        Chapter, session.chapter_id
    ):
        raise ValueError("Session chapter is missing.")
    questions = ordered_session_questions(db, session)
    chapter_payload, chapters_payload = session_chapter_payloads(db, session, questions)
    rows = progress_rows(db, session.id)
    audio_rows = stored_audio(db, session.id)
    audio_row = preferred_audio(audio_rows)
    question_by_id = {question.id: question for question in questions}
    states = review_state_map(
        db, session.student_id, [row.question_id for row in rows]
    )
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
        chapter=chapter_payload,
        chapters=chapters_payload,
        kind=getattr(session, "kind", None) or "chapter",
        review_scope=getattr(session, "review_scope", None),
        review_scope_id=getattr(session, "review_scope_id", None),
        minutes=getattr(session, "review_minutes", None),
        total_questions=len(questions),
        language=session.language,
        current_question_index=session.current_question_index,
        progress=[
            progress_out(
                row,
                question_by_id.get(row.question_id),
                review_state=states.get(row.question_id),
            )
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


def home_recent_sessions(
    db: Session, sessions: list[LearningSession]
) -> list[HomeRecentSession]:
    """Serialize the recent-session card with one chapter and one count query.

    The report page still uses ``session_state`` when it needs progress and
    audio. Home never renders those, so it must not pay for them.
    """
    if not sessions:
        return []
    # Review sessions have no chapter to join: the card renders from the
    # stored summary's subject_names, so they cost no extra query here.
    chapter_ids = {s.chapter_id for s in sessions if s.chapter_id}
    chapters = (
        {
            chapter.id: chapter
            for chapter in db.scalars(
                select(Chapter).where(Chapter.id.in_(chapter_ids))
            ).all()
        }
        if chapter_ids
        else {}
    )
    counts = (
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
    recent: list[HomeRecentSession] = []
    for session in sessions:
        row = _home_recent_row(db, session, chapters, counts)
        if row is not None:
            recent.append(row)
    return recent


def _home_recent_row(
    db: Session,
    session: LearningSession,
    chapters: dict[str, Chapter],
    counts: dict[str, int],
) -> HomeRecentSession | None:
    chapter = chapters.get(session.chapter_id) if session.chapter_id else None
    if session.chapter_id and chapter is None:
        return None
    summary = session.summary if isinstance(session.summary, dict) else {}
    return HomeRecentSession(
        session_id=session.id,
        status=session.status,
        chapter=(
            chapter_summary(db, chapter, question_count=counts.get(chapter.id, 0))
            if chapter
            else None
        ),
        kind=getattr(session, "kind", None) or "chapter",
        subject_names=[str(name) for name in (summary.get("subject_names") or [])],
        current_question_index=session.current_question_index or 0,
        summary=session.summary,
        xp_earned=session.xp_earned,
        started_at=to_local(session.started_at) or session.started_at,
        completed_at=to_local(session.completed_at),
    )


def _active_by_chapter(db: Session, user: User) -> dict[str, tuple[str, int]]:
    """Newest active session per chapter, with its question position.

    Review sessions are skipped: they have no chapter, so they can never
    resume a chapter card. The position rides along because
    ``recent_sessions`` holds completed sessions only — home cannot derive
    an open session's place from them.
    """
    by_chapter: dict[str, tuple[str, int]] = {}
    for active in db.scalars(
        select(LearningSession)
        .where(
            LearningSession.student_id == user.id,
            LearningSession.status == "active",
        )
        .order_by(LearningSession.started_at.desc())
    ).all():
        if (getattr(active, "kind", None) or "chapter") != "review" and active.chapter_id:
            by_chapter.setdefault(
                active.chapter_id, (active.id, int(active.current_question_index or 0))
            )
    return by_chapter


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
            active_question_index=(
                int(active_session.current_question_index or 0) if active_session else None
            ),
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

    active_by_chapter = _active_by_chapter(db, user)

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
                active_session_id=(
                    active_by_chapter.get(chapter.id, (None, None))[0]
                ),
                active_question_index=(
                    active_by_chapter.get(chapter.id, (None, None))[1]
                ),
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
