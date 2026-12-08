from __future__ import annotations

import pytest
from pipecat.frames.frames import (
    InputAudioRawFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection

from app.core.session_cost import SessionLedger
from app.voice.speech_gate import SpeechGateProcessor


class Recorder(SpeechGateProcessor):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.out: list = []

    async def push_frame(self, frame, direction=FrameDirection.DOWNSTREAM) -> None:
        self.out.append(frame)


def audio(ms: int = 100) -> InputAudioRawFrame:
    return InputAudioRawFrame(
        audio=b"\x00" * int(16000 * 2 * ms / 1000),
        sample_rate=16000,
        num_channels=1,
    )


def forwarded(recorder: Recorder) -> int:
    return sum(isinstance(frame, InputAudioRawFrame) for frame in recorder.out)


@pytest.mark.asyncio
async def test_silence_is_not_forwarded_to_the_provider():
    gate = Recorder(preroll_ms=400, tail_ms=0)
    for _ in range(10):
        await gate.process_frame(audio(), FrameDirection.DOWNSTREAM)
    assert forwarded(gate) == 0


@pytest.mark.asyncio
async def test_speech_flushes_the_preroll_so_the_first_word_survives():
    ledger = SessionLedger()
    gate = Recorder(preroll_ms=400, tail_ms=0, ledger=ledger)
    for _ in range(6):
        await gate.process_frame(audio(), FrameDirection.DOWNSTREAM)
    await gate.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)

    assert forwarded(gate) == 4  # the last 400 ms, not all 600
    await gate.process_frame(audio(), FrameDirection.DOWNSTREAM)
    assert forwarded(gate) == 5
    assert ledger.stt_seconds == pytest.approx(0.5, abs=0.01)


@pytest.mark.asyncio
async def test_the_gate_closes_after_the_endpointing_tail():
    gate = Recorder(preroll_ms=0, tail_ms=0)
    await gate.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
    await gate.process_frame(audio(), FrameDirection.DOWNSTREAM)
    assert forwarded(gate) == 1

    await gate.process_frame(VADUserStoppedSpeakingFrame(), FrameDirection.DOWNSTREAM)
    await gate.process_frame(audio(), FrameDirection.DOWNSTREAM)
    assert forwarded(gate) == 1


@pytest.mark.asyncio
async def test_tutor_playback_is_not_sent_to_stt_but_barge_in_still_is():
    gate = Recorder(preroll_ms=400, tail_ms=0)
    gate.set_assistant_speaking(True)
    for _ in range(3):
        await gate.process_frame(audio(), FrameDirection.DOWNSTREAM)
    assert forwarded(gate) == 0

    # The child talks over the tutor: local VAD fires before STT sees a frame.
    await gate.process_frame(VADUserStartedSpeakingFrame(), FrameDirection.DOWNSTREAM)
    await gate.process_frame(audio(), FrameDirection.DOWNSTREAM)
    assert forwarded(gate) == 4


@pytest.mark.asyncio
async def test_forward_all_keeps_the_old_stream_but_still_counts_it():
    ledger = SessionLedger()
    gate = Recorder(preroll_ms=0, tail_ms=0, ledger=ledger, forward_all=True)
    for _ in range(3):
        await gate.process_frame(audio(), FrameDirection.DOWNSTREAM)
    assert forwarded(gate) == 3
    assert ledger.stt_seconds == pytest.approx(0.3, abs=0.01)
