"""One-shot server voices for surfaces that have no live session."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..settings import Settings, get_settings
from ..database import get_db
from ..dependencies import AudioUser
from ..database_models import Question
from ..providers.deepgram.readback_tts import DeepgramTTS, DeepgramTTSError
from app.tutor.pedagogy.grading import question_text
from ..tutor.language import LANGUAGES
from ..providers.sarvam import SarvamError, SarvamTTS
from ..voice.speech_text import pause_parts
from ..voice.speech_assets import TTSClip, lookup_clip
from ..voice.word_marks import MarksError, WordMarks, normalise_marks

router = APIRouter(prefix="/api/voice", tags=["voice"])
logger = logging.getLogger(__name__)

# Languages whose read-back uses the same Sarvam voice as the live recitation.
# English stays on Deepgram's Indian English voice.
SARVAM_READBACK_LANGUAGES = frozenset(
    code for code, profile in LANGUAGES.items() if profile.readback_provider == "sarvam"
)


def _audio_headers(marks: WordMarks) -> dict[str, str]:
    """Revalidate every time: the URL is stable, the clip behind it may not be."""
    return {
        "Cache-Control": "private, max-age=0, must-revalidate",
        "ETag": f'"{marks.text_sha256}"',
    }


def _not_modified(request: Request, marks: WordMarks) -> bool:
    etag = f'"{marks.text_sha256}"'
    candidates = {
        value.strip()
        for value in (request.headers.get("if-none-match") or "").split(",")
        if value.strip()
    }
    return etag in candidates or f"W/{etag}" in candidates


def _validated_marks(clip: TTSClip, *, source: str = "voice") -> WordMarks:
    """Never slice a row the canonical builder rejects."""
    try:
        return normalise_marks(
            source,
            clip.words.as_dict(),
            text=clip.text,
            duration_ms=clip.duration_ms,
        )
    except MarksError as exc:
        raise HTTPException(
            status_code=404,
            detail=(
                "This word's timing is unavailable. Run the word-mark upgrade "
                "(python -m app.backfill_word_marks --upgrade-marks)."
            ),
        ) from exc


def readback_provider(language: str, settings: Settings) -> str:
    """Which one-shot voice reads this language."""
    normalized = (language or "en").strip().lower()
    if normalized in SARVAM_READBACK_LANGUAGES and settings.sarvam_ready:
        return "sarvam"
    return "deepgram"


@router.get("/tts")
async def speak(
    request: Request,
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
            headers = _audio_headers(cached.words)
            if _not_modified(request, cached.words):
                return Response(status_code=304, headers=headers)
            return Response(
                content=cached.to_wav(),
                media_type="audio/wav",
                headers=headers,
            )
        try:
            audio, media_type = await SarvamTTS(settings).synthesize(text, language)
        except SarvamError as exc:
            # The provider's message can carry its endpoint and response body.
            # Keep that in the server log; the browser only needs to know the
            # read-back is unavailable.
            logger.warning("Sarvam read-back failed: %s", exc)
            raise HTTPException(
                status_code=502, detail="The read-back voice is unavailable."
            ) from exc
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
        logger.warning("Deepgram read-back is unavailable: %s", exc)
        raise HTTPException(
            status_code=502, detail="The read-back voice is unavailable."
        ) from exc
    return StreamingResponse(
        tts.stream(text, language),
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/word")
async def speak_word(
    request: Request,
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
            try:
                clip = await lookup_clip(part, language, settings, strict=True)
            except MarksError as exc:
                raise HTTPException(
                    status_code=404,
                    detail=(
                        "This word's timing is unavailable. Run the word-mark "
                        "upgrade (python -m app.backfill_word_marks --upgrade-marks)."
                    ),
                ) from exc
            if clip is not None:
                marks = _validated_marks(clip)
                span = marks.word(index - offset)
                if span is not None and span.start_ms < span.end_ms:
                    headers = _audio_headers(marks)
                    if _not_modified(request, marks):
                        return Response(status_code=304, headers=headers)
                    return Response(
                        content=clip.slice_wav(span.start_ms, span.end_ms),
                        media_type="audio/wav",
                        headers=headers,
                    )
            break
        offset += len(words)
    raise HTTPException(
        status_code=404,
        detail="This word has not been compiled yet. Run the audio job.",
    )


__all__ = ["readback_provider", "router"]
