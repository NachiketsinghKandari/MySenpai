"""Stop paying the speech provider to listen to silence.

The mic is open for the whole lesson so the child can barge in, but only a
fraction of that audio is the child talking. Deepgram and Sarvam both bill the
audio they receive, so forwarding the tutor's own voice and the quiet between
questions is the single largest avoidable cost in a session.

This gate sits between the local VAD and the provider. VAD still sees every
frame (that is what keeps barge-in working), but the provider only gets the
child's speech:

* a short pre-roll from before VAD fired, so the first word is not clipped;
* the speech itself;
* a tail long enough for the provider's endpointing to close the turn.

The tail is the price of correctness: Deepgram ends a turn on ~2 s of silence,
so removing that silence would remove the turn boundary.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque

from pipecat.frames.frames import (
    Frame,
    InputAudioRawFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from ..core.session_cost import SessionLedger

logger = logging.getLogger(__name__)


class SpeechGateProcessor(FrameProcessor):
    def __init__(
        self,
        *,
        preroll_ms: int = 400,
        tail_ms: int = 2800,
        reopen_ms: int = 800,
        ledger: SessionLedger | None = None,
        forward_all: bool = False,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._preroll_ms = max(0, int(preroll_ms))
        self._tail_s = max(0.0, float(tail_ms) / 1000.0)
        self._reopen_s = max(0.0, float(reopen_ms) / 1000.0)
        self._ledger = ledger
        # `forward_all` keeps the old always-streaming behaviour, but still
        # counts the audio so the cost ledger stays honest in that mode.
        self._forward_all = forward_all
        self._ring: deque[InputAudioRawFrame] = deque()
        self._ring_ms = 0.0
        self._vad_speaking = False
        self._assistant_speaking = False
        self._open_until = 0.0

    def set_assistant_speaking(self, speaking: bool) -> None:
        """Called by the tutor when playback starts, ends or is interrupted."""
        was_speaking = self._assistant_speaking
        self._assistant_speaking = bool(speaking)
        if not speaking and was_speaking and not self._vad_speaking:
            # Playback just ended. Re-open a short tail so an utterance that
            # the nudge interrupted can still reach the provider's endpointing;
            # zeroing it at playback *start* amputated exactly that turn.
            self._open_until = max(self._open_until, self._now() + self._reopen_s)

    def _now(self) -> float:
        return asyncio.get_running_loop().time()

    def _remember(self, frame: InputAudioRawFrame) -> None:
        if self._preroll_ms <= 0:
            return
        self._ring.append(frame)
        self._ring_ms += self._frame_ms(frame)
        while self._ring and self._ring_ms > self._preroll_ms:
            dropped = self._ring.popleft()
            self._ring_ms -= self._frame_ms(dropped)

    @staticmethod
    def _frame_ms(frame: InputAudioRawFrame) -> float:
        rate = frame.sample_rate or 16000
        channels = frame.num_channels or 1
        return len(frame.audio) / max(1, rate * channels * 2) * 1000.0

    async def _forward(self, frame: InputAudioRawFrame, direction: FrameDirection) -> None:
        if self._ledger is not None:
            self._ledger.count_listening(self._frame_ms(frame) / 1000.0)
        await self.push_frame(frame, direction)

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)

        if isinstance(frame, InputAudioRawFrame) and direction == FrameDirection.DOWNSTREAM:
            if self._forward_all:
                await self._forward(frame, direction)
                return
            open_now = not self._assistant_speaking and (
                self._vad_speaking or self._now() < self._open_until
            )
            if open_now:
                await self._forward(frame, direction)
            else:
                # Keep the last few hundred milliseconds so a barge-in or a
                # late VAD trigger still sends the first word.
                self._remember(frame)
            return

        if isinstance(frame, VADUserStartedSpeakingFrame):
            self._vad_speaking = True
            # Speech that starts over the tutor is a barge-in, not an echo; the
            # tutor already cut playback when it saw the same VAD frame.
            self._assistant_speaking = False
            self._open_until = self._now() + self._tail_s
            waiting = list(self._ring)
            self._ring.clear()
            self._ring_ms = 0.0
            for buffered in waiting:
                await self._forward(buffered, direction)
            await self.push_frame(frame, direction)
            return

        if isinstance(frame, VADUserStoppedSpeakingFrame):
            self._vad_speaking = False
            self._open_until = max(self._open_until, self._now() + self._tail_s)
            await self.push_frame(frame, direction)
            return

        await self.push_frame(frame, direction)
