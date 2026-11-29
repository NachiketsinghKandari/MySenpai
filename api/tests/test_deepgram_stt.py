from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

from pipecat.frames.frames import VADUserStoppedSpeakingFrame
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.deepgram.stt import DeepgramSTTService

from app.routers.pipecat_ws import DEEPGRAM_LANGUAGES
from app.services.deepgram_stt import NonFinalizingDeepgramSTT
from pipecat.transcriptions.language import Language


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
    assert DEEPGRAM_LANGUAGES["hi"] is Language.HI_IN
    assert DEEPGRAM_LANGUAGES["mr"] is Language.MR_IN
    # Hinglish is Roman script; hi-IN would return Devanagari and break grading.
    assert DEEPGRAM_LANGUAGES["hinglish"] is Language.EN_IN
