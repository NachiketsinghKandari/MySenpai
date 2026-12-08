from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

from pipecat.frames.frames import VADUserStoppedSpeakingFrame
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.transcriptions.language import Language

from app.routers.live_tutor_ws import (
    DEEPGRAM_LANGUAGES,
    STT_LANGUAGES,
)
from app.providers.deepgram.streaming_stt import (
    MAX_KEYTERMS,
    NonFinalizingDeepgramSTT,
    build_keyterms,
)
from app.voice.voice_catalog import TTS_LANGUAGES


def _service(cls):
    service = cls(api_key="test-key")
    connection = MagicMock()
    connection.send_finalize = AsyncMock()
    service._connection = connection
    return service, connection


def _vad_stop() -> VADUserStoppedSpeakingFrame:
    # stop_secs=0 keeps the base handler from starting a TTFB task, which needs
    # a running pipeline. The finalize branch is independent of that value.
    return VADUserStoppedSpeakingFrame(stop_secs=0.0)


def test_stock_deepgram_finalises_on_vad_stop():
    """Guard the reason this subclass exists."""
    service, connection = _service(DeepgramSTTService)
    asyncio.run(service.process_frame(_vad_stop(), FrameDirection.DOWNSTREAM))
    connection.send_finalize.assert_awaited_once()


def test_non_finalizing_deepgram_ignores_vad_stop():
    service, connection = _service(NonFinalizingDeepgramSTT)
    asyncio.run(service.process_frame(_vad_stop(), FrameDirection.DOWNSTREAM))
    connection.send_finalize.assert_not_awaited()
    assert service.vad_finalize_suppressed == 1


def test_non_finalizing_deepgram_still_handles_start_frames():
    service, connection = _service(NonFinalizingDeepgramSTT)
    from pipecat.frames.frames import VADUserStartedSpeakingFrame

    asyncio.run(
        service.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
    )
    connection.send_finalize.assert_not_awaited()
    assert service.vad_finalize_suppressed == 0


def test_deepgram_language_is_mapped_per_session_language():
    assert DEEPGRAM_LANGUAGES["en"] is Language.EN_IN
    # Nova-3 rejects the region-tagged "hi-IN"/"mr-IN" tags on the streaming
    # handshake; its supported streaming tags are the base "hi" and "mr".
    assert DEEPGRAM_LANGUAGES["hi"] is Language.HI
    assert DEEPGRAM_LANGUAGES["mr"] is Language.MR
    # Hinglish is Roman script; hi-IN would return Devanagari and break grading.
    assert DEEPGRAM_LANGUAGES["hinglish"] is Language.EN_IN


def test_per_session_language_maps_are_explicit_and_correct():
    # Deepgram (Nova-3 streaming) uses the base hi/mr tags; the Sarvam maps use
    # the region-tagged variants for their own API.
    assert DEEPGRAM_LANGUAGES["hi"] is Language.HI
    assert DEEPGRAM_LANGUAGES["mr"] is Language.MR
    assert DEEPGRAM_LANGUAGES["hinglish"] is Language.EN_IN

    assert STT_LANGUAGES["hi"] is Language.HI_IN
    assert STT_LANGUAGES["mr"] is Language.MR_IN
    assert STT_LANGUAGES["hinglish"] is Language.HI_IN

    assert TTS_LANGUAGES["hi"] == "hi-IN"
    assert TTS_LANGUAGES["mr"] == "mr-IN"
    assert TTS_LANGUAGES["hinglish"] == "hi-IN"


def test_keyterms_split_answer_fragments_and_dedupe():
    terms = build_keyterms(
        "Light",
        ["objects that give out light", "candles, bulbs, sun", "Candles"],
        "luminous, translucent ,, luminous",
    )
    assert terms == [
        "Light",
        "objects that give out light",
        "candles",
        "bulbs",
        "sun",
        "luminous",
        "translucent",
    ]


def test_keyterms_are_capped_and_stripped():
    terms = build_keyterms(None, [f"  term {i} . " for i in range(MAX_KEYTERMS + 10)])
    assert len(terms) == MAX_KEYTERMS
    assert terms[0] == "term 0"
    assert all(not term.startswith(" ") and not term.endswith(".") for term in terms)


def test_keyterms_reject_overlong_terms():
    terms = build_keyterms(None, ["x" * 101, "ok"])
    assert terms == ["ok"]


def test_keyterms_and_filler_words_reach_the_connection():
    service = NonFinalizingDeepgramSTT(
        api_key="test-key",
        filler_words=True,
        settings=NonFinalizingDeepgramSTT.Settings(
            keyterm=["luminous", "frosted glass"]
        ),
    )
    kwargs = service._build_connect_kwargs()
    assert kwargs["keyterm"] == ["luminous", "frosted glass"]
    assert (
        kwargs["request_options"]["additional_query_parameters"]["filler_words"]
        == "true"
    )
