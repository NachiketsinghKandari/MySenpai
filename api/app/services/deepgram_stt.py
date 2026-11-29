from __future__ import annotations

import logging

from pipecat.frames.frames import Frame, VADUserStoppedSpeakingFrame
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.stt_service import STTService

logger = logging.getLogger(__name__)


class NonFinalizingDeepgramSTT(DeepgramSTTService):
    """Deepgram STT that never finalises on a local VAD stop frame.

    Pipecat's ``DeepgramSTTService.process_frame`` sends Deepgram a ``Finalize``
    message every time it sees a ``VADUserStoppedSpeakingFrame``. With Silero's
    short stop window that ends the utterance at the first breath and truncates
    a child's answer, which is why the English pipeline previously ran without
    any local VAD at all.

    This subclass keeps the local VAD (barge-in, idle timing, speech.start/end
    events) but leaves turn boundaries to Deepgram's own endpointing
    (``endpointing`` / ``utterance_end_ms`` and the ``speech_final`` flag).
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.vad_finalize_suppressed = 0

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


__all__ = ["NonFinalizingDeepgramSTT"]
