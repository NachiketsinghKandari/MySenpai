from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.tutor.pedagogy.completion import finalize_lesson
from app.tutor.pedagogy.grading import chunk_labels

from ..api_audio import audio_response
from ..api_schemas import SessionCreated, SessionCreateRequest, SessionState
from ..api_serializers import (
    chapter_summary,
    preferred_audio,
    progress_out,
    question_out,
    review_chapter_summary,
    session_state,
    stored_audio,
)
from ..core import authorization as access
from ..database_models import (
    Chapter,
    Classroom,
    LearningSession,
    Question,
    QuestionProgress,
    SessionAudio,
    User,
)
from ..dependencies import AudioUser, CurrentUser, DbSession
from ..session_questions import session_questions

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def progress_for(
    session: LearningSession, question: Question, *, position: int | None = None
) -> QuestionProgress:
    labels = chunk_labels(question)
    return QuestionProgress(
        session_id=session.id,
        question_id=question.id,
        stage="ask",
        attempts=0,
        landed_labels=[],
        missing_labels=labels,
        complete=False,
        position=position,
    )


def created_payload(
    db: Session,
    session: LearningSession,
    *,
    voice_provider: str,
    stt_provider: str,
) -> SessionCreated:
    """The SessionCreated contract for both session kinds.

    A chapter session reports its chapter. A review session has no single
    chapter, so it reports the synthesized mixed-review card; the questions
    come from the session's own snapshot either way.
    """
    chapter = db.get(Chapter, session.chapter_id) if session.chapter_id else None
    if not chapter and session.kind != "review":
        raise HTTPException(status_code=500, detail="Chapter missing.")
    questions = session_questions(db, session)
    if not questions:
        raise HTTPException(
            status_code=409,
            detail=(
                "This session has no questions."
                if session.kind == "review"
                else "This chapter has no questions yet."
            ),
        )
    index = min(session.current_question_index, len(questions) - 1)
    question = questions[index]
    progress = db.scalar(
        select(QuestionProgress).where(
            QuestionProgress.session_id == session.id,
            QuestionProgress.question_id == question.id,
        )
    )
    if not progress:
        progress = progress_for(session, question)
        db.add(progress)
        db.commit()
        db.refresh(progress)
    return SessionCreated(
        session_id=session.id,
        chapter=(
            chapter_summary(db, chapter)
            if chapter
            else review_chapter_summary(session, question_count=len(questions))
        ),
        question=question_out(question),
        progress=progress_out(progress, question),
        language=session.language,
        voice_provider=voice_provider,
        stt_provider=stt_provider,
    )


@router.post("", response_model=SessionCreated)
def create_session(
    payload: SessionCreateRequest,
    user: CurrentUser,
    db: DbSession,
) -> SessionCreated:
    from ..settings import VOICE_LANGUAGES, get_settings

    settings = get_settings()
    chapter = access.visible_chapter(db, user, payload.chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found.")
    # The chapter decides the recitation language. The request field stays for
    # older clients, but it is intentionally ignored: an English chapter is
    # recited in English, a Hindi chapter in Hindi.
    chapter_language = (chapter.language or "en").strip().lower()
    if chapter_language not in VOICE_LANGUAGES:
        chapter_language = "en"

    assignment = None
    if payload.assignment_id:
        assignment = access.assignment_for_student(
            db, user, payload.assignment_id, chapter.id
        )
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found.")

    existing = db.scalar(
        select(LearningSession)
        .where(
            LearningSession.student_id == user.id,
            LearningSession.chapter_id == chapter.id,
            LearningSession.status == "active",
        )
        .order_by(LearningSession.started_at.desc())
    )
    if existing:
        session = existing
        changed = False
        if session.language != chapter_language:
            session.language = chapter_language
            changed = True
        # Starting the same chapter from a class assignment should move the
        # open session to that class, not leave it on the first enrollment.
        if assignment and session.assignment_id != assignment.id:
            session.assignment_id = assignment.id
            session.classroom_id = assignment.classroom_id
            changed = True
        if changed:
            db.commit()
    else:
        if assignment:
            classroom = db.get(Classroom, assignment.classroom_id)
        else:
            classroom = access.classroom_for_chapter(db, user, chapter.id)
        session = LearningSession(
            student_id=user.id,
            chapter_id=chapter.id,
            classroom_id=classroom.id if classroom else None,
            language=chapter_language,
            assignment_id=assignment.id if assignment else None,
            current_question_index=0,
            status="active",
        )
        db.add(session)
        db.flush()
        questions = db.scalars(
            select(Question).where(Question.chapter_id == chapter.id).order_by(Question.number)
        ).all()
        for question in questions:
            db.add(progress_for(session, question))
        db.commit()
        db.refresh(session)
    voice_provider, stt_provider = settings.resolve_voice_providers(chapter_language)
    return created_payload(
        db,
        session,
        voice_provider=voice_provider,
        stt_provider=stt_provider,
    )


@router.get("", response_model=list[SessionState])
def list_sessions(user: CurrentUser, db: DbSession) -> list[SessionState]:
    sessions = db.scalars(
        select(LearningSession)
        .where(LearningSession.student_id == user.id)
        .order_by(LearningSession.started_at.desc())
        .limit(30)
    ).all()
    return [session_state(db, session) for session in sessions]


@router.get("/{session_id}", response_model=SessionState)
def get_session(session_id: str, user: CurrentUser, db: DbSession) -> SessionState:
    session = db.get(LearningSession, session_id)
    if not session or session.student_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found.")
    return session_state(db, session)


@router.get("/{session_id}/audio")
def get_session_audio(session_id: str, user: AudioUser, db: DbSession):
    """Stream the best available recording for a session.

    A per-question mix contains both the child and the tutor; it wins over the
    legacy single-track recordings. Use ``/audio/{recording_id}`` (or the
    ``audio_segments`` list on the session) to pick a specific question.
    """
    session = _authorized_session(session_id, user, db)
    rows = stored_audio(db, session.id)
    row = preferred_audio(rows)
    if not row:
        raise HTTPException(status_code=404, detail="No audio for this session.")
    return audio_response(session.id, row)


@router.get("/{session_id}/audio/{recording_id}")
def get_session_audio_segment(
    session_id: str,
    recording_id: str,
    user: AudioUser,
    db: DbSession,
):
    """Stream one recorded track or one question's mixed recording."""
    session = _authorized_session(session_id, user, db)
    row = db.get(SessionAudio, recording_id)
    if not row or row.session_id != session.id or row.status != "stored":
        raise HTTPException(status_code=404, detail="Recording not found.")
    return audio_response(session.id, row)


def _authorized_session(session_id: str, user: User, db: DbSession) -> LearningSession:
    session = db.get(LearningSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    allowed = session.student_id == user.id
    if not allowed and user.role == "teacher":
        allowed = access.teacher_can_read_session(db, user, session)
    if not allowed:
        raise HTTPException(status_code=404, detail="Session not found.")
    return session


@router.post("/{session_id}/end", response_model=SessionState)
def end_session(session_id: str, user: CurrentUser, db: DbSession) -> SessionState:
    session = db.get(LearningSession, session_id)
    if not session or session.student_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found.")
    finalize_lesson(db, session)
    return session_state(db, session)
