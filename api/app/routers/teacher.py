"""Teacher studio: classes, rosters, student progress and session review.

Every route is scoped to the signed-in teacher. A class belongs to one
teacher; a student is visible only while enrolled in one of that teacher's
classes; a session is visible when its student is on that roster. The student
recitation surface is untouched — this router only reads what the child has
already produced.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..settings import VOICE_LANGUAGES
from ..dependencies import AudioUser, CurrentUser, DbSession
from ..database_models import (
    Assignment,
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
from ..api_schemas import (
    ClassroomOut,
    TeacherAssignmentSummary,
    TeacherAudioOut,
    TeacherChapterDetail,
    TeacherChapterOption,
    TeacherChapterQuestion,
    TeacherChapterUpdate,
    TeacherClassCard,
    TeacherClassDetail,
    TeacherOverview,
    TeacherQuestionState,
    TeacherQuestionUpdate,
    TeacherRosterStudent,
    TeacherSessionDetail,
    TeacherSessionSummary,
    TeacherStudentCard,
    TeacherStudentChapter,
    TeacherStudentDetail,
    TeacherTurnOut,
    UserOut,
)
from ..core import authorization as access
from ..content.ingestion import (
    ExtractedQuestion,
    ExtractionResult,
    comparison_from_chunks,
    parse_comparison,
    question_rows,
)
from ..platform.object_storage import get_object_storage
from ..time_utils import to_local

router = APIRouter(prefix="/api/teacher", tags=["teacher"])


def _require_teacher(user: User) -> None:
    if user.role != "teacher":
        raise HTTPException(status_code=403, detail="Teacher account required.")


def _teacher_class(db: Session, user: User, class_id: str) -> Classroom:
    _require_teacher(user)
    classroom = db.get(Classroom, class_id)
    if not classroom or classroom.teacher_id != user.id:
        raise HTTPException(status_code=404, detail="Class not found.")
    return classroom


def _teacher_class_ids(db: Session, user: User) -> list[str]:
    return access.teacher_class_ids(db, user)


def _enrolled_student_ids(db: Session, class_ids: list[str]) -> list[str]:
    if not class_ids:
        return []
    return list(
        db.scalars(
            select(Enrollment.student_id)
            .where(
                Enrollment.classroom_id.in_(class_ids),
                Enrollment.status == "active",
            )
            .distinct()
        ).all()
    )


def _access_session(db: Session, user: User, session_id: str) -> LearningSession:
    """A teacher may review a session of her chapter, for a student on her roster."""
    _require_teacher(user)
    session = db.get(LearningSession, session_id)
    if not session or not access.teacher_can_read_session(db, user, session):
        raise HTTPException(status_code=404, detail="Session not found.")
    return session


def _summary_for(session: LearningSession) -> tuple[int, int, str | None]:
    summary = session.summary or {}
    completed = int(summary.get("completed_questions") or 0)
    total = int(summary.get("total_questions") or 0)
    headline = summary.get("headline") if isinstance(summary.get("headline"), str) else None
    return completed, total, headline


def _canonical_audio(rows: list[SessionAudio]) -> list[SessionAudio]:
    """Prefer one mixed recording per question over the legacy tracks.

    A new session stores a mix, a microphone track and an assistant track.
    Counting all three would triple the duration and show every question
    twice in the teacher's player.
    """
    mixes = sorted(
        (row for row in rows if (row.track or "") == "mix" and row.question_number),
        key=lambda row: (row.question_number or 0, row.created_at),
    )
    if mixes:
        return mixes
    assistant = [row for row in rows if (row.track or "") == "assistant"]
    return assistant or rows


def _session_summaries(
    db: Session, sessions: list[LearningSession]
) -> list[TeacherSessionSummary]:
    if not sessions:
        return []

    session_ids = [session.id for session in sessions]
    student_ids = {session.student_id for session in sessions}
    chapter_ids = {session.chapter_id for session in sessions}
    class_ids = {session.classroom_id for session in sessions if session.classroom_id}

    students = {
        row.id: row
        for row in db.scalars(select(User).where(User.id.in_(student_ids))).all()
    }
    chapters = {
        row.id: row
        for row in db.scalars(select(Chapter).where(Chapter.id.in_(chapter_ids))).all()
    }
    classrooms = (
        {
            row.id: row
            for row in db.scalars(select(Classroom).where(Classroom.id.in_(class_ids))).all()
        }
        if class_ids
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

    out: list[TeacherSessionSummary] = []
    for session in sessions:
        student = students.get(session.student_id)
        chapter = chapters.get(session.chapter_id)
        classroom = classrooms.get(session.classroom_id or "")
        completed, total, headline = _summary_for(session)
        audio_rows = _canonical_audio(audio_by_session.get(session.id, []))
        out.append(
            TeacherSessionSummary(
                session_id=session.id,
                student_id=session.student_id,
                student_name=student.name if student else "Student",
                student_avatar_tone=student.avatar_tone if student else "teal",
                classroom_id=session.classroom_id,
                classroom_name=classroom.name if classroom else None,
                chapter_id=session.chapter_id,
                chapter_title=chapter.title if chapter else "Chapter",
                status=session.status,
                started_at=to_local(session.started_at) or session.started_at,
                completed_at=to_local(session.completed_at),
                completed_questions=completed,
                total_questions=total,
                headline=headline,
                xp_earned=session.xp_earned,
                turn_count=int(turn_counts.get(session.id, 0)),
                audio_segments=len(audio_rows),
                has_audio=bool(audio_rows),
                duration_ms=sum(int(row.duration_ms or 0) for row in audio_rows),
            )
        )
    return out


def _class_card(
    db: Session,
    classroom: Classroom,
    *,
    student_count: int,
    sessions: list[LearningSession],
) -> TeacherClassCard:
    active_assignments = (
        db.scalar(
            select(func.count(Assignment.id)).where(
                Assignment.classroom_id == classroom.id,
                Assignment.active.is_(True),
            )
        )
        or 0
    )
    latest = sessions[0] if sessions else None
    return TeacherClassCard(
        id=classroom.id,
        name=classroom.name,
        class_level=classroom.class_level,
        subject=classroom.subject,
        join_code=classroom.join_code,
        invite_path=(
            f"/join/{classroom.invite_token}" if classroom.invite_token else None
        ),
        invite_expires_at=to_local(classroom.invite_expires_at),
        student_count=student_count,
        active_assignments=int(active_assignments),
        sessions_total=len(sessions),
        last_activity=to_local(latest.started_at) if latest else None,
        latest_session_id=latest.id if latest else None,
    )


@router.get("/overview", response_model=TeacherOverview)
def overview(user: CurrentUser, db: DbSession) -> TeacherOverview:
    _require_teacher(user)
    class_ids = _teacher_class_ids(db, user)
    classrooms = (
        list(
            db.scalars(
                select(Classroom)
                .where(Classroom.id.in_(class_ids))
                .order_by(Classroom.created_at)
            ).all()
        )
        if class_ids
        else []
    )
    student_ids = sorted(set(_enrolled_student_ids(db, class_ids)))
    chapter_ids = access.teacher_chapter_ids(db, user)

    sessions = (
        list(
            db.scalars(
                select(LearningSession)
                .where(
                    LearningSession.student_id.in_(student_ids),
                    LearningSession.chapter_id.in_(chapter_ids),
                )
                .order_by(LearningSession.started_at.desc())
            ).all()
        )
        if student_ids and chapter_ids
        else []
    )

    week_ago = datetime.now(UTC) - timedelta(days=7)
    this_week = 0
    for session in sessions:
        started = session.started_at
        if started and started.tzinfo is None:
            started = started.replace(tzinfo=UTC)
        if started and started >= week_ago:
            this_week += 1

    classes: list[TeacherClassCard] = []
    for classroom in classrooms:
        class_sessions = [s for s in sessions if s.classroom_id == classroom.id]
        count = (
            db.scalar(
                select(func.count(Enrollment.id)).where(
                    Enrollment.classroom_id == classroom.id,
                    Enrollment.status == "active",
                )
            )
            or 0
        )
        classes.append(
            _class_card(
                db,
                classroom,
                student_count=int(count),
                sessions=sorted(
                    class_sessions, key=lambda s: s.started_at, reverse=True
                ),
            )
        )

    students = (
        list(
            db.scalars(
                select(User).where(User.id.in_(student_ids)).order_by(User.name)
            ).all()
        )
        if student_ids
        else []
    )
    class_by_id = {classroom.id: classroom for classroom in classrooms}
    student_class: dict[str, Classroom] = {}
    for enrollment in db.scalars(
        select(Enrollment)
        .where(
            Enrollment.classroom_id.in_(class_ids),
            Enrollment.status == "active",
        )
        .order_by(Enrollment.created_at)
    ).all():
        classroom = class_by_id.get(enrollment.classroom_id)
        if classroom:
            student_class.setdefault(enrollment.student_id, classroom)

    summaries = _session_summaries(db, sessions)
    by_student: dict[str, list[TeacherSessionSummary]] = {}
    for summary in summaries:
        by_student.setdefault(summary.student_id, []).append(summary)

    student_cards: list[TeacherStudentCard] = []
    for student in students:
        classroom = student_class.get(student.id)
        if not classroom:
            continue
        mine = by_student.get(student.id, [])
        latest = mine[0] if mine else None
        student_cards.append(
            TeacherStudentCard(
                id=student.id,
                name=student.name,
                avatar_tone=student.avatar_tone,
                class_id=classroom.id,
                class_name=classroom.name,
                class_level=classroom.class_level,
                streak=student.streak,
                xp=student.xp,
                sessions_total=len(mine),
                last_session_at=latest.started_at if latest else None,
                last_session_id=latest.session_id if latest else None,
                last_session_status=latest.status if latest else None,
                completed_questions=latest.completed_questions if latest else 0,
                total_questions=latest.total_questions if latest else 0,
                has_audio=latest.has_audio if latest else False,
            )
        )

    return TeacherOverview(
        teacher=UserOut.model_validate(user),
        classes=classes,
        students=student_cards,
        student_count=len(student_ids),
        sessions_this_week=this_week,
        recent_sessions=summaries[:12],
    )


@router.get("/chapters", response_model=list[TeacherChapterOption])
def chapters(user: CurrentUser, db: DbSession) -> list[TeacherChapterOption]:
    """Chapters this teacher can assign: her own plus the shared library."""
    _require_teacher(user)
    rows = list(
        db.scalars(
            select(Chapter)
            .where(
                or_(Chapter.teacher_id == user.id, Chapter.visibility == "library")
            )
            .order_by(Chapter.sort_order, Chapter.title)
        ).all()
    )
    if not rows:
        return []

    chapter_ids = [row.id for row in rows]
    owned_ids = set(access.teacher_chapter_ids(db, user))
    question_counts = dict(
        db.execute(
            select(Question.chapter_id, func.count(Question.id))
            .where(Question.chapter_id.in_(chapter_ids))
            .group_by(Question.chapter_id)
        ).all()
    )
    assignment_counts = dict(
        db.execute(
            select(Assignment.chapter_id, func.count(Assignment.id))
            .join(Classroom, Classroom.id == Assignment.classroom_id)
            .where(
                Classroom.teacher_id == user.id,
                Assignment.chapter_id.in_(chapter_ids),
                Assignment.active.is_(True),
            )
            .group_by(Assignment.chapter_id)
        ).all()
    )
    student_ids = access.teacher_student_ids(db, user)
    recital_counts = (
        dict(
            db.execute(
                select(LearningSession.chapter_id, func.count(LearningSession.id))
                .where(
                    LearningSession.chapter_id.in_(chapter_ids),
                    LearningSession.student_id.in_(student_ids),
                )
                .group_by(LearningSession.chapter_id)
            ).all()
        )
        if student_ids
        else {}
    )

    return [
        TeacherChapterOption(
            id=row.id,
            title=row.title,
            subject_id=row.subject_id,
            question_count=int(question_counts.get(row.id, 0)),
            owned=row.id in owned_ids,
            assignment_count=int(assignment_counts.get(row.id, 0)),
            recital_count=int(recital_counts.get(row.id, 0)),
        )
        for row in rows
    ]


def _visible_teacher_chapter(db: Session, user: User, chapter_id: str) -> Chapter:
    chapter = access.visible_chapter(db, user, chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found.")
    return chapter


def _editable_chapter(db: Session, user: User, chapter_id: str) -> Chapter:
    chapter = _visible_teacher_chapter(db, user, chapter_id)
    if chapter.teacher_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the teacher who added this chapter can edit it.",
        )
    return chapter


def _chapter_question_out(question: Question) -> TeacherChapterQuestion:
    return TeacherChapterQuestion(
        id=question.id,
        number=question.number,
        kind=question.kind,
        prompt=question.prompt,
        answer=question.expected_answer or "",
        key_points=list(question.key_points or []),
        comparison=comparison_from_chunks(question.recall_chunks or []),
    )


def _teacher_chapter_detail(
    db: Session, user: User, chapter: Chapter
) -> TeacherChapterDetail:
    subject = db.get(Subject, chapter.subject_id)
    questions = list(
        db.scalars(
            select(Question)
            .where(Question.chapter_id == chapter.id)
            .order_by(Question.number)
        ).all()
    )
    return TeacherChapterDetail(
        id=chapter.id,
        title=chapter.title,
        summary=chapter.summary,
        class_level=chapter.class_level,
        language=chapter.language or "en",
        subject_id=chapter.subject_id,
        subject_name=subject.name if subject else "",
        question_count=len(questions),
        can_edit=chapter.teacher_id == user.id,
        questions=[_chapter_question_out(question) for question in questions],
    )


@router.patch("/chapters/{chapter_id}", response_model=TeacherChapterDetail)
def update_chapter(
    chapter_id: str,
    payload: TeacherChapterUpdate,
    user: CurrentUser,
    db: DbSession,
) -> TeacherChapterDetail:
    """Rename or re-describe a chapter the teacher added."""
    _require_teacher(user)
    chapter = _editable_chapter(db, user, chapter_id)
    if payload.title is not None:
        title = payload.title.strip()
        if len(title) < 2:
            raise HTTPException(status_code=400, detail="Write a chapter name.")
        chapter.title = title
    if payload.summary is not None:
        chapter.summary = payload.summary.strip()
    if payload.language is not None:
        language = payload.language.strip().lower()
        if language not in VOICE_LANGUAGES:
            raise HTTPException(
                status_code=400,
                detail="Choose English, Hindi, Hinglish, or Marathi.",
            )
        chapter.language = language
    db.commit()
    return _teacher_chapter_detail(db, user, chapter)


@router.get("/chapters/{chapter_id}", response_model=TeacherChapterDetail)
def chapter_detail(
    chapter_id: str, user: CurrentUser, db: DbSession
) -> TeacherChapterDetail:
    """The teacher's reading view: every question with its printed answer."""
    _require_teacher(user)
    chapter = _visible_teacher_chapter(db, user, chapter_id)
    return _teacher_chapter_detail(db, user, chapter)


@router.put(
    "/chapters/{chapter_id}/questions/{question_id}",
    response_model=TeacherChapterQuestion,
)
def update_chapter_question(
    chapter_id: str,
    question_id: str,
    payload: TeacherQuestionUpdate,
    user: CurrentUser,
    db: DbSession,
) -> TeacherChapterQuestion:
    """Correct one question without touching the rest of the chapter.

    Changing the answer also rebuilds the grader chunks, so a corrected answer
    is what the recitation actually listens for.
    """
    _require_teacher(user)
    chapter = _editable_chapter(db, user, chapter_id)
    question = db.get(Question, question_id)
    if not question or question.chapter_id != chapter.id:
        raise HTTPException(status_code=404, detail="Question not found.")

    prompt = payload.prompt.strip()
    answer = payload.answer.strip()
    if len(prompt) < 3 or len(answer) < 3:
        raise HTTPException(status_code=400, detail="Write the question and its answer.")

    comparison = (
        parse_comparison(payload.comparison.model_dump())
        if payload.comparison is not None
        else None
    )
    if payload.comparison is not None and (
        comparison is None
        or not comparison.left.label.strip()
        or not comparison.right.label.strip()
        or not comparison.left.points
        or not comparison.right.points
    ):
        raise HTTPException(
            status_code=400,
            detail="Name both sides and give each side at least one point.",
        )

    key_points = [point.strip() for point in payload.key_points if point.strip()][:8]
    item = ExtractedQuestion(
        question=prompt,
        answer=answer,
        key_points=key_points,
        comparison=comparison,
    )
    row = question_rows(ExtractionResult(title=chapter.title, questions=[item]))[0]
    question.kind = row["kind"]
    question.prompt = row["prompt"]
    question.hint = row["hint"]
    question.expected_answer = row["expected_answer"]
    question.recall_chunks = row["recall_chunks"]
    question.key_points = row["key_points"]
    # A teacher correction is the owner of this row now. The seed content sync
    # must never overwrite it on the next deploy.
    question.origin = "teacher"
    question.content_version = 0
    db.commit()
    return _chapter_question_out(question)


@router.get("/classes/{class_id}", response_model=TeacherClassDetail)
def class_detail(class_id: str, user: CurrentUser, db: DbSession) -> TeacherClassDetail:
    classroom = _teacher_class(db, user, class_id)
    students = list(
        db.scalars(
            select(User)
            .join(Enrollment, Enrollment.student_id == User.id)
            .where(
                Enrollment.classroom_id == classroom.id,
                Enrollment.status == "active",
            )
            .order_by(User.name)
        ).all()
    )
    chapter_ids = access.teacher_chapter_ids(db, user)
    sessions = (
        list(
            db.scalars(
                select(LearningSession)
                .where(
                    LearningSession.classroom_id == classroom.id,
                    LearningSession.chapter_id.in_(chapter_ids),
                )
                .order_by(LearningSession.started_at.desc())
            ).all()
        )
        if chapter_ids
        else []
    )
    summaries = _session_summaries(db, sessions)
    by_student: dict[str, list[TeacherSessionSummary]] = {}
    for summary in summaries:
        by_student.setdefault(summary.student_id, []).append(summary)

    roster: list[TeacherRosterStudent] = []
    for student in students:
        mine = by_student.get(student.id, [])
        latest = mine[0] if mine else None
        roster.append(
            TeacherRosterStudent(
                id=student.id,
                name=student.name,
                email=student.email,
                avatar_tone=student.avatar_tone,
                class_level=student.class_level,
                streak=student.streak,
                xp=student.xp,
                sessions_total=len(mine),
                last_session_at=latest.started_at if latest else None,
                last_session_id=latest.session_id if latest else None,
                last_session_status=latest.status if latest else None,
                completed_questions=latest.completed_questions if latest else 0,
                total_questions=latest.total_questions if latest else 0,
                headline=latest.headline if latest else None,
                has_audio=latest.has_audio if latest else False,
            )
        )

    assignment_rows = list(
        db.scalars(
            select(Assignment)
            .join(Chapter, Chapter.id == Assignment.chapter_id)
            .where(
                Assignment.classroom_id == classroom.id,
                access.content_clause(db, user),
            )
            .order_by(Assignment.created_at.desc())
        ).all()
    )
    assignment_ids = [assignment.id for assignment in assignment_rows]
    assignment_chapters = (
        {
            chapter.id: chapter
            for chapter in db.scalars(
                select(Chapter).where(
                    Chapter.id.in_(
                        {assignment.chapter_id for assignment in assignment_rows}
                    )
                )
            ).all()
        }
        if assignment_rows
        else {}
    )
    submitted_by_assignment = (
        dict(
            db.execute(
                select(
                    LearningSession.assignment_id,
                    func.count(func.distinct(LearningSession.student_id)),
                )
                .where(
                    LearningSession.assignment_id.in_(assignment_ids),
                    LearningSession.status == "completed",
                )
                .group_by(LearningSession.assignment_id)
            ).all()
        )
        if assignment_ids
        else {}
    )
    assignments: list[TeacherAssignmentSummary] = []
    student_count = len(students)
    for assignment in assignment_rows:
        chapter = assignment_chapters.get(assignment.chapter_id)
        submitted = submitted_by_assignment.get(assignment.id, 0)
        assignments.append(
            TeacherAssignmentSummary(
                id=assignment.id,
                title=assignment.title,
                chapter_id=assignment.chapter_id,
                chapter_title=chapter.title if chapter else "Chapter",
                active=assignment.active,
                due_at=to_local(assignment.due_at),
                submitted_students=int(submitted),
                student_count=student_count,
            )
        )

    card = _class_card(
        db, classroom, student_count=student_count, sessions=sessions
    )
    return TeacherClassDetail(
        classroom=card,
        students=roster,
        assignments=assignments,
        recent_sessions=summaries[:20],
    )


@router.get("/students/{student_id}", response_model=TeacherStudentDetail)
def student_detail(
    student_id: str, user: CurrentUser, db: DbSession
) -> TeacherStudentDetail:
    _require_teacher(user)
    student = db.get(User, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    classroom = db.scalar(
        select(Classroom)
        .join(Enrollment, Enrollment.classroom_id == Classroom.id)
        .where(
            Classroom.teacher_id == user.id,
            Enrollment.student_id == student.id,
            Enrollment.status == "active",
        )
        .order_by(Enrollment.created_at)
    )
    if not classroom:
        raise HTTPException(status_code=404, detail="Student not found.")

    chapter_ids = access.teacher_chapter_ids(db, user)
    sessions = (
        list(
            db.scalars(
                select(LearningSession)
                .where(
                    LearningSession.student_id == student.id,
                    LearningSession.chapter_id.in_(chapter_ids),
                )
                .order_by(LearningSession.started_at.desc())
            ).all()
        )
        if chapter_ids
        else []
    )
    summaries = _session_summaries(db, sessions)

    chapter_latest: dict[str, TeacherSessionSummary] = {}
    for summary in summaries:
        if summary.status != "completed":
            continue
        chapter_latest.setdefault(summary.chapter_id, summary)

    chapters: list[TeacherStudentChapter] = []
    for chapter_id, summary in chapter_latest.items():
        session = db.get(LearningSession, summary.session_id)
        if not session:
            continue
        payload = session.summary or {}
        chapters.append(
            TeacherStudentChapter(
                chapter_id=chapter_id,
                chapter_title=summary.chapter_title,
                session_id=summary.session_id,
                question_count=summary.total_questions,
                completed_questions=summary.completed_questions,
                started_at=summary.started_at,
                completed_at=summary.completed_at,
                headline=payload.get("headline")
                if isinstance(payload.get("headline"), str)
                else None,
                landed=[
                    str(item) for item in (payload.get("strengths") or []) if item
                ],
                grow=[str(item) for item in (payload.get("grow") or []) if item],
            )
        )

    completed = sum(1 for session in sessions if session.status == "completed")
    latest = summaries[0] if summaries else None
    return TeacherStudentDetail(
        student=UserOut.model_validate(student),
        classroom=ClassroomOut.model_validate(classroom),
        sessions_total=len(sessions),
        sessions_completed=completed,
        last_active=latest.started_at if latest else None,
        latest_session_id=latest.session_id if latest else None,
        chapters=chapters,
        sessions=summaries[:60],
    )


@router.get("/sessions/{session_id}", response_model=TeacherSessionDetail)
def session_detail(
    session_id: str, user: CurrentUser, db: DbSession
) -> TeacherSessionDetail:
    session = _access_session(db, user, session_id)
    summary = _session_summaries(db, [session])[0]

    progress: list[TeacherQuestionState] = []
    for row in db.scalars(
        select(QuestionProgress)
        .join(Question, Question.id == QuestionProgress.question_id)
        .where(QuestionProgress.session_id == session.id)
        .order_by(Question.number)
    ).all():
        question = db.get(Question, row.question_id)
        if not question:
            continue
        progress.append(
            TeacherQuestionState(
                question_id=question.id,
                number=question.number,
                prompt=question.prompt,
                complete=bool(row.complete),
                attempts=int(row.attempts or 0),
                landed=list(row.landed_labels or []),
                missing=list(row.missing_labels or []),
            )
        )

    started = to_local(session.started_at) or session.started_at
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
        question = db.get(Question, row.question_id) if row.question_id else None
        turns.append(
            TeacherTurnOut(
                id=row.id,
                speaker=row.speaker,
                kind=row.kind,
                text=row.text,
                question_id=row.question_id,
                question=question.prompt if question else None,
                at=at,
                elapsed_s=(
                    max(0, int((at - started).total_seconds()))
                    if at and started
                    else None
                ),
                pause_before_ms=pause_ms,
            )
        )
        previous_at = at

    audio_rows = list(
        db.scalars(
            select(SessionAudio)
            .where(SessionAudio.session_id == session.id, SessionAudio.status == "stored")
            .order_by(SessionAudio.created_at)
        ).all()
    )
    audio: list[TeacherAudioOut] = []
    for row in _canonical_audio(audio_rows):
        track = row.track or "mic"
        label = (
            f"Question {row.question_number}"
            if track == "mix" and row.question_number
            else "Tara only" if track == "assistant" else "Full session"
        )
        audio.append(
            TeacherAudioOut(
                id=row.id,
                duration_ms=int(row.duration_ms or 0),
                byte_size=int(row.byte_size or 0),
                content_type=row.content_type,
                track=track,
                question_number=row.question_number,
                label=label,
                created_at=to_local(row.created_at),
                url=f"/api/teacher/sessions/{session.id}/audio/{row.id}",
            )
        )

    return TeacherSessionDetail(
        session=summary,
        summary=session.summary,
        progress=progress,
        turns=turns,
        audio=audio,
        transcript_available=bool(turns),
    )


@router.get("/sessions/{session_id}/audio/{audio_id}")
def session_audio(
    session_id: str,
    audio_id: str,
    user: AudioUser,
    db: DbSession,
):
    """Stream one recording segment, or redirect to a short-lived R2 URL.

    ``AudioUser`` accepts the bearer header or the query token used by an
    <audio> element; the route does not decode the JWT itself.
    """
    session = _access_session(db, user, session_id)
    row = db.get(SessionAudio, audio_id)
    if not row or row.session_id != session.id or row.status != "stored":
        raise HTTPException(status_code=404, detail="Recording not found.")

    storage = get_object_storage()
    if not storage.enabled:
        raise HTTPException(status_code=503, detail="Object storage is not configured.")

    path = storage.local_path(row.object_key)
    if path:
        return FileResponse(
            path,
            media_type=row.content_type,
            filename=f"{session_id}-{audio_id}.wav",
        )

    url = storage.presigned_get_url(row.object_key)
    if not url:
        raise HTTPException(status_code=404, detail="Recording object is missing.")
    return RedirectResponse(url, status_code=307)


__all__ = ["router"]
