"""One-shot server voices for surfaces that have no live session."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.responses import StreamingResponse

from ..config import Settings, get_settings
from ..deps import AudioUser
from ..services.deepgram_tts import DeepgramTTS, DeepgramTTSError
from ..services.sarvam import SarvamError, SarvamTTS

router = APIRouter(prefix="/api/voice", tags=["voice"])

# Hindi and Marathi use the same Sarvam voice as the live recitation, so the
# reading page and the tutor never switch accents mid-chapter. English stays on
# Deepgram's Indian English voice.
SARVAM_READBACK_LANGUAGES = frozenset({"hi", "mr", "hinglish"})


def readback_provider(language: str, settings: Settings) -> str:
    """Which one-shot voice reads this language."""
    normalized = (language or "en").strip().lower()
    if normalized in SARVAM_READBACK_LANGUAGES and settings.sarvam_ready:
        return "sarvam"
    return "deepgram"


@router.get("/tts")
async def speak(
    text: Annotated[str, Query(min_length=1, max_length=2400)],
    user: AudioUser,
    language: Annotated[str, Query(max_length=20)] = "en",
) -> Response:
    """Synthesize a short read-back for the reading page.

    GET with the audio token, like the recording routes: an <audio> element
    can start playing inside the click that asked for it, so mobile browsers
    do not drop the read-back as an un-gestured autoplay.
    """
    settings = get_settings()
    provider = readback_provider(language, settings)
    if provider == "sarvam":
        try:
            audio, media_type = await SarvamTTS(settings).synthesize(text, language)
        except SarvamError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return Response(
            content=audio,
            media_type=media_type,
            headers={"Cache-Control": "no-store"},
        )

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


__all__ = ["readback_provider", "router"]
