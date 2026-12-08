"""One response path for recorded audio.

Both the student history and the teacher review stream the same objects. A
local copy wins because ``auto`` storage may have it even when the advertised
backend is R2; otherwise the browser follows a short-lived signed URL.
"""

from __future__ import annotations

from fastapi import HTTPException
from fastapi.responses import FileResponse, RedirectResponse

from .database_models import SessionAudio
from .platform.object_storage import get_object_storage


def audio_response(session_id: str, row: SessionAudio):
    storage = get_object_storage()
    if not storage.enabled:
        raise HTTPException(status_code=503, detail="Object storage is not configured.")

    path = storage.local_path(row.object_key)
    filename = f"{session_id}-{row.id}.wav"
    if path:
        return FileResponse(path, media_type=row.content_type, filename=filename)

    url = storage.presigned_get_url(row.object_key)
    if not url:
        raise HTTPException(status_code=404, detail="Audio object is missing.")
    return RedirectResponse(url, status_code=307)


__all__ = ["audio_response"]
