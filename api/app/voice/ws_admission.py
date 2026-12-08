"""One admission gate for every voice socket.

Authentication, session ownership and the Origin policy are the same for the
Pipecat transport and the browser fallback. Keeping them here means a fix to
one socket cannot leave the other open.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from fastapi import WebSocket
from sqlalchemy.orm import Session

from ..database_models import LearningSession, User
from ..dependencies import user_from_ws_token
from ..settings import Settings
from .origin_policy import origin_allowed

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VoiceAdmission:
    user: User
    session: LearningSession


async def reject_voice_socket(websocket: WebSocket, message: str, code: int) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "error", "message": message})
    await websocket.close(code=code)


async def admit_voice_socket(
    *,
    websocket: WebSocket,
    db: Session,
    session_id: str,
    token: str | None,
    settings: Settings,
) -> VoiceAdmission | None:
    """Return the signed-in owner of the session, or reject the socket."""
    user = user_from_ws_token(db, token)
    if not user:
        await reject_voice_socket(websocket, "Sign in first.", 4401)
        return None

    session = db.get(LearningSession, session_id)
    if not session or session.student_id != user.id:
        await reject_voice_socket(websocket, "Session not found.", 4404)
        return None

    origin = websocket.headers.get("origin")
    if not origin_allowed(origin, settings):
        logger.warning("Rejected voice session %s from origin %s", session_id, origin)
        await reject_voice_socket(
            websocket,
            "This page is not allowed to open a voice session.",
            4403,
        )
        return None

    return VoiceAdmission(user=user, session=session)
