"""One-shot server voices for surfaces that have no live session."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.tutor.pedagogy.grading import question_text

from ..core.authorization import visible_chapter
from ..database import get_db
from ..database_models import Question
from ..dependencies import AudioUser
from ..providers.contracts import MAX_TTS_CHARS, ProviderError
from ..providers.registry import build_readback_tts
from ..settings import Settings, get_settings
from ..tutor.language import LANGUAGES
from ..voice.speech_assets import TTSClip, lookup_clip
from ..voice.speech_text import pause_parts
from ..voice.word_marks import MarksError, WordMarks, normalise_marks

router = APIRouter(prefix="/api/voice", tags=["voice"])
logger = logging.getLogger(__name__)

# Languages whose read-back uses the same Sarvam voice as the live recitation.
# English is included: its compiled clips already exist, so the reading page
# can serve them instead of paying Deepgram on every click. Deepgram is still
# the fallback when Sarvam is not configured.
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


def _cached_readback_response(request: Request, clip: TTSClip) -> Response:
    """Serve a compiled clip, or 304 when the browser already has it."""
    headers = _audio_headers(clip.words)
    if _not_modified(request, clip.words):
        return Response(status_code=304, headers=headers)
    return Response(
        content=clip.to_wav(),
        media_type="audio/wav",
        headers=headers,
    )


def _marks_unavailable(exc: MarksError) -> HTTPException:
    """The one 404 for a mark row the canonical builder rejects."""
    return HTTPException(
        status_code=404,
        detail=(
            "This word's timing is unavailable. Run the word-mark upgrade "
            "(python -m app.backfill_word_marks --upgrade-marks)."
        ),
    )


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
        raise _marks_unavailable(exc) from exc


def readback_provider(language: str, settings: Settings) -> str:
    """Which one-shot voice reads this language."""
    normalized = (language or "en").strip().lower()
    if normalized in SARVAM_READBACK_LANGUAGES and settings.sarvam_ready:
        return "sarvam"
    return "deepgram"


@router.get("/tts")
async def speak(
    request: Request,
    text: Annotated[str, Query(min_length=1, max_length=MAX_TTS_CHARS)],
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
    try:
        voice = build_readback_tts(provider, settings)
    except ProviderError as exc:
        logger.warning("%s read-back is not configured: %s", provider, exc)
        raise HTTPException(
            status_code=503, detail="Server voice is not configured."
        ) from exc

    if voice.cacheable:
        cached = await lookup_clip(text, language, settings)
        if cached is not None:
            logger.info(
                "readback cache hit language=%s provider=%s key=%s",
                language,
                provider,
                cached.cache_key,
            )
            return _cached_readback_response(request, cached)
        logger.info("readback cache miss language=%s provider=%s", language, provider)

    try:
        if voice.cacheable:
            audio, media_type = await voice.synthesize(text, language)
            return Response(
                content=audio,
                media_type=media_type,
                headers={"Cache-Control": "no-store"},
            )
        return StreamingResponse(
            voice.stream(text, language),
            media_type=voice.media_type,
            headers={"Cache-Control": "no-store"},
        )
    except ProviderError as exc:
        # The provider's message can carry its endpoint and response body.
        # Keep that in the server log; the browser only needs to know the
        # read-back is unavailable.
        logger.warning("%s read-back failed: %s", provider, exc)
        raise HTTPException(
            status_code=502, detail="The read-back voice is unavailable."
        ) from exc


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
    # Same visibility rule as the chapter reads: a signed-in user must not be
    # able to pull word audio (and prompt timing) from an unpublished or
    # another teacher's class chapter by guessing ids.
    if question is None or visible_chapter(db, user, question.chapter_id) is None:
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
                raise _marks_unavailable(exc) from exc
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
