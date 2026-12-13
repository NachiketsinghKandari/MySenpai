from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.tutor.pedagogy.completion import finalize_lesson

from ..api_audio import audio_response
from ..api_schemas import SessionCreated, SessionCreateRequest, SessionState
from ..api_serializers import preferred_audio, session_state, stored_audio
from ..core import authorization as access
from ..database_models import LearningSession, SessionAudio, User
from ..dependencies import AudioUser, CurrentUser, DbSession
from ..session_creation import chapter_session, created_payload, review_session
from ..teacher_review import own_question_ids

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("", response_model=SessionCreated)
def create_session(
    payload: SessionCreateRequest,
    user: CurrentUser,
    db: DbSession,
) -> SessionCreated:
    from ..settings import get_settings

    settings = get_settings()
    if payload.kind == "review":
        session, language = review_session(db, user, payload)
    else:
        session, language = chapter_session(db, user, payload)
    voice_provider, stt_provider = settings.resolve_voice_providers(language)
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
    own_ids = _teacher_review_own_ids(db, user, session)
    if own_ids is not None:
        # A teacher who owns one question in a shared review must never be
        # handed another teacher's recording (Greptile P1 on PR #16).
        rows = [row for row in rows if row.question_id in own_ids]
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
    own_ids = _teacher_review_own_ids(db, user, session)
    if own_ids is not None and row.question_id not in own_ids:
        raise HTTPException(status_code=404, detail="Recording not found.")
    return audio_response(session.id, row)


def _teacher_review_own_ids(db, user: User, session: LearningSession) -> set[str] | None:
    """Her question ids when a teacher reads a review session, else None.

    None means unrestricted (the student owner, or a chapter session whose
    single owning teacher passed ``teacher_can_read_session``).
    """
    if user.role == "teacher" and (getattr(session, "kind", None) or "chapter") == "review":
        return own_question_ids(db, user.id, session)
    return None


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
