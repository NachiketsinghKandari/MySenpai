"""One-shot server voices for surfaces that have no live session."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..db import get_db
from ..deps import AudioUser
from ..models import Question
from ..services.deepgram_tts import DeepgramTTS, DeepgramTTSError
from ..services.dialogue import question_text
from ..services.sarvam import SarvamError, SarvamTTS
from ..services.speech_text import pause_parts
from ..services.tts_assets import lookup_clip

router = APIRouter(prefix="/api/voice", tags=["voice"])

# Hindi and Marathi use the same Sarvam voice as the live recitation, so the
# reading page and the tutor never switch accents mid-chapter. English stays on
# Deepgram's Indian English voice.
SARVAM_READBACK_LANGUAGES = frozenset({"hi", "mr", "hinglish"})

# A compiled clip is addressed by the hash of its own text, so it can never
# change. Let the browser and the CDN keep it; a repeat then costs nothing and
# is instant.
IMMUTABLE_AUDIO = {"Cache-Control": "private, max-age=86400, immutable"}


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
        cached = await lookup_clip(text, language, settings)
        if cached is not None:
            return Response(
                content=cached.to_wav(),
                media_type="audio/wav",
                headers=IMMUTABLE_AUDIO,
            )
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


@router.get("/word")
async def speak_word(
    question_id: Annotated[str, Query(min_length=1, max_length=64)],
    index: Annotated[int, Query(ge=0, le=200)],
    user: AudioUser,
    db: Annotated[Session, Depends(get_db)],
    language: Annotated[str, Query(max_length=20)] = "en",
) -> Response:
    """Play one word from a compiled question.

    This is the point of the word marks: a child who is stuck on a single word
    hears that word from the clip already in storage, with no synthesis call.
    ``index`` counts words in the spoken prompt, across its pause split.
    """
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found.")
    settings = get_settings()
    text = question_text(question, language)
    offset = 0
    for part in [item for item in pause_parts(text) if item.strip()]:
        words = part.split()
        if index < offset + len(words):
            clip = await lookup_clip(part, language, settings)
            if clip is not None:
                span = clip.word(index - offset)
                if span is not None:
                    return Response(
                        content=clip.slice_wav(span["s"], span["e"]),
                        media_type="audio/wav",
                        headers=IMMUTABLE_AUDIO,
                    )
            break
        offset += len(words)
    raise HTTPException(
        status_code=404,
        detail="This word has not been compiled yet. Run the audio job.",
    )


__all__ = ["readback_provider", "router"]
