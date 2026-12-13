from __future__ import annotations

import logging
from collections.abc import Iterable

from pipecat.frames.frames import Frame, VADUserStoppedSpeakingFrame
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.stt_service import STTService

from ...database_models import Chapter
from ...session_questions import ordered_session_questions
from ...tutor.language import profile_for
from ..contracts import SttRequest

logger = logging.getLogger(__name__)

# Deepgram's guidance is 20-50 terms; the hard limit is 500 tokens per
# request, so a chapter's key points fit comfortably.
MAX_KEYTERMS = 50
MAX_KEYTERM_CHARS = 100


def build_keyterms(
    chapter_title: str | None,
    key_points: Iterable[str],
    extra: str = "",
) -> list[str]:
    """Terms to boost for one chapter, in Deepgram's keyterm format.

    Key points are whole answer fragments ("candles, bulbs, sun"), so comma
    pieces become their own terms. Keyterms are phrases, not comma lists:
    commas would make Deepgram boost one literal string and match nothing.
    """
    terms: list[str] = []
    seen: set[str] = set()

    def add(raw: object) -> None:
        if raw is None:
            return
        term = " ".join(str(raw).split()).strip(" .,;:!?\"'")
        if not term or len(term) > MAX_KEYTERM_CHARS:
            return
        lowered = term.casefold()
        if lowered in seen:
            return
        seen.add(lowered)
        terms.append(term)

    # Deepgram treats a comma inside one keyterm as a literal string and boosts
    # nothing, so every source is split into separate terms.
    sources = [chapter_title, *key_points, extra]
    for source in sources:
        if source is None:
            continue
        for piece in str(source).split(","):
            add(piece)

    return terms[:MAX_KEYTERMS]


class NonFinalizingDeepgramSTT(DeepgramSTTService):
    """Deepgram STT that never finalises on a local VAD stop frame.

    Pipecat's ``DeepgramSTTService.process_frame`` sends Deepgram a ``Finalize``
    message every time it sees a ``VADUserStoppedSpeakingFrame``. With Silero's
    short stop window that ends the utterance at the first breath and truncates
    a child's answer, which is why the English pipeline previously ran without
    any local VAD at all.

    This subclass keeps the local VAD (barge-in, idle timing, speech.start/end
    events) but leaves turn boundaries to Deepgram's own endpointing
    (the ``endpointing`` / ``speech_final`` pair), with the tutor's own silence
    timer as a backstop when no ``speech_final`` arrives.
    """

    def __init__(self, *args, filler_words: bool = True, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.vad_finalize_suppressed = 0
        self.filler_words = filler_words

    def _build_connect_kwargs(self) -> dict:
        kwargs = super()._build_connect_kwargs()
        # Deepgram's typed live settings do not expose filler_words, but the
        # WebSocket upgrade accepts it as a query parameter. Keeping "um"/"uh"
        # in the transcript is what the child actually said.
        if self.filler_words:
            kwargs["request_options"] = {
                "additional_query_parameters": {"filler_words": "true"}
            }
        return kwargs

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        if isinstance(frame, VADUserStoppedSpeakingFrame):
            # Run the base STT handling (metrics, downstream propagation) but
            # skip the Deepgram Finalize that the parent class would send.
            await STTService.process_frame(self, frame, direction)
            self.vad_finalize_suppressed += 1
            logger.debug(
                "Ignored local VAD stop for Deepgram finalize; "
                "turn ends on utterance_end (total=%s).",
                self.vad_finalize_suppressed,
            )
            return

        await super().process_frame(frame, direction)


def _keyterms(request: SttRequest) -> list[str]:
    """Chapter key points as Nova-3 keyterms, English only."""
    settings = request.settings
    if not settings.deepgram_keyterm or request.language not in {"en", "hinglish"}:
        return []
    if "nova-3" not in settings.deepgram_stt_model:
        return []
    if request.db is None or request.session is None:
        return []
    # The session snapshot (not the session's chapter): a review set spans
    # chapters, so its keyterms come from exactly the questions it asks.
    questions = ordered_session_questions(request.db, request.session)
    chapter = (
        request.db.get(Chapter, questions[0].chapter_id)
        if questions
        else request.db.get(Chapter, getattr(request.session, "chapter_id", None))
    )
    points = [
        point for question in questions for point in (question.key_points or [])
    ]
    return build_keyterms(
        chapter.title if chapter else None,
        points,
        settings.deepgram_keyterm_extra,
    )


def build_live(request: SttRequest) -> NonFinalizingDeepgramSTT:
    """The Pipecat Deepgram streaming service for one session language."""
    from pipecat.transcriptions.language import Language

    profile = profile_for(request.language)
    options: dict = {
        "model": request.settings.deepgram_stt_model,
        "language": Language(profile.stt_deepgram),
        "interim_results": True,
        "punctuate": True,
        "smart_format": True,
        "endpointing": request.settings.deepgram_endpointing_ms,
    }
    keyterms = _keyterms(request)
    if keyterms:
        options["keyterm"] = keyterms
        logger.info("Deepgram keyterms: %d", len(keyterms))
    return NonFinalizingDeepgramSTT(
        api_key=request.settings.deepgram_api_key or "",
        sample_rate=16000,
        filler_words=request.settings.deepgram_filler_words,
        settings=NonFinalizingDeepgramSTT.Settings(**options),
    )


__all__ = ["NonFinalizingDeepgramSTT", "build_keyterms", "build_live"]
