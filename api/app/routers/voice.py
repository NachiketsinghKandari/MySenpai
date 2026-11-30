"""One-shot server voices for surfaces that have no live session."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from ..config import get_settings
from ..deps import AudioUser
from ..services.deepgram_tts import DeepgramTTS, DeepgramTTSError

router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.get("/tts")
async def speak(
    text: Annotated[str, Query(min_length=1, max_length=2400)],
    user: AudioUser,
    language: Annotated[str, Query(max_length=20)] = "en",
) -> StreamingResponse:
    """Synthesize a short read-back with Deepgram Flux TTS.

    GET with the audio token, like the recording routes: an <audio> element
    can start playing inside the click that asked for it, so mobile browsers
    do not drop the read-back as an un-gestured autoplay.
    """
    settings = get_settings()
    if not settings.deepgram_ready:
        raise HTTPException(status_code=503, detail="Server voice is not configured.")
    try:
        tts = DeepgramTTS(settings)
    except DeepgramTTSError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return StreamingResponse(
        tts.stream(text, language),
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )
