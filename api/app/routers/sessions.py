from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import AudioUser, CurrentUser, DbSession
from ..models import (
    Chapter,
    Classroom,
    LearningSession,
    Question,
    QuestionProgress,
    SessionAudio,
    User,
)
from ..schemas import ProgressOut, SessionCreated, SessionCreateRequest, SessionState
from ..serializers import chapter_summary, question_out, session_state
from ..services import access
from ..services.dialogue import build_summary, chunk_labels, is_question_covered
from ..services.object_storage import get_object_storage

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _progress_for(session: LearningSession, question: Question) -> QuestionProgress:
    labels = chunk_labels(question)
    return QuestionProgress(
        session_id=session.id,
        question_id=question.id,
        stage="ask",
        attempts=0,
        landed_labels=[],
        missing_labels=labels,
        complete=False,
    )


def _first_question(db: Session, session: LearningSession) -> tuple[Question, QuestionProgress]:
    questions = db.scalars(
        select(Question).where(Question.chapter_id == session.chapter_id).order_by(Question.number)
    ).all()
    if not questions:
        raise HTTPException(status_code=409, detail="This chapter has no questions yet.")
    index = min(session.current_question_index, len(questions) - 1)
    question = questions[index]
    progress = db.scalar(
        select(QuestionProgress).where(
            QuestionProgress.session_id == session.id,
            QuestionProgress.question_id == question.id,
        )
    )
    if not progress:
        progress = _progress_for(session, question)
        db.add(progress)
        db.commit()
        db.refresh(progress)
    return question, progress


def _created_payload(
    db: Session,
    session: LearningSession,
    *,
    voice_provider: str,
    stt_provider: str,
) -> SessionCreated:
    chapter = db.get(Chapter, session.chapter_id)
    if not chapter:
        raise HTTPException(status_code=500, detail="Chapter missing.")
    question, progress = _first_question(db, session)
    return SessionCreated(
        session_id=session.id,
        chapter=chapter_summary(db, chapter),
        question=question_out(question),
        progress=ProgressOut(
            question_id=progress.question_id,
            stage=progress.stage,
            attempts=progress.attempts,
            landed=list(progress.landed_labels or []),
            missing=list(progress.missing_labels or []),
            complete=progress.complete,
        ),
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
    from ..config import VOICE_LANGUAGES, get_settings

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
            db.add(_progress_for(session, question))
        db.commit()
        db.refresh(session)
    voice_provider, stt_provider = settings.resolve_voice_providers(chapter_language)
    return _created_payload(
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
    rows = list(
        db.scalars(
            select(SessionAudio)
            .where(SessionAudio.session_id == session.id, SessionAudio.status == "stored")
            .order_by(SessionAudio.created_at.asc())
        ).all()
    )
    mixes = [row for row in rows if (row.track or "") == "mix" and row.question_number]
    assistant = [row for row in rows if (row.track or "") == "assistant"]
    row = (
        min(mixes, key=lambda item: item.question_number or 0)
        if mixes
        else assistant[-1]
        if assistant
        else rows[-1]
        if rows
        else None
    )
    if not row:
        raise HTTPException(status_code=404, detail="No audio for this session.")
    return _audio_response(session, row)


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
    return _audio_response(session, row)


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


def _audio_response(session: LearningSession, row: SessionAudio):
    storage = get_object_storage()
    if not storage.enabled:
        raise HTTPException(status_code=503, detail="Object storage is not configured.")

    # In `auto` mode a file may have fallen back to local disk even though the
    # backend advertises R2. Serve the local copy first when it exists.
    path = storage.local_path(row.object_key)
    filename = f"{session.id}-{row.id}.wav"
    if path:
        return FileResponse(path, media_type=row.content_type, filename=filename)

    url = storage.presigned_get_url(row.object_key)
    if not url:
        raise HTTPException(status_code=404, detail="Audio object is missing.")
    return RedirectResponse(url, status_code=307)


@router.post("/{session_id}/end", response_model=SessionState)
def end_session(session_id: str, user: CurrentUser, db: DbSession) -> SessionState:
    session = db.get(LearningSession, session_id)
    if not session or session.student_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found.")
    if session.status != "completed":
        questions = db.scalars(
            select(Question).where(Question.chapter_id == session.chapter_id).order_by(Question.number)
        ).all()
        progress_rows = db.scalars(
            select(QuestionProgress).where(QuestionProgress.session_id == session.id)
        ).all()
        progress_map = {
            row.question_id: {
                "landed": list(row.landed_labels or []),
                "missing": list(row.missing_labels or []),
                "complete": bool(row.complete),
            }
            for row in progress_rows
        }
        session.summary = build_summary(list(questions), progress_map)
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)
        by_id = {question.id: question for question in questions}
        covered = [
            row
            for row in progress_rows
            if row.question_id in by_id
            and is_question_covered(
                by_id[row.question_id],
                landed=list(row.landed_labels or []),
                missing=list(row.missing_labels or []),
                complete=bool(row.complete),
            )
        ]
        session.xp_earned = 10 * len(covered)
        user.xp += session.xp_earned
        db.commit()
        db.refresh(session)
    return session_state(db, session)
