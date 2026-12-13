from __future__ import annotations

import asyncio
import struct
import wave
from array import array
from pathlib import Path

from factories import FakeObjectStorage

from app.voice.session_recorder import QuestionAudioMixer


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _tone(seconds: float, rate: int, amplitude: int) -> bytes:
    count = int(seconds * rate)
    return b"".join(struct.pack("<h", amplitude) for _ in range(count))


def _read_wav(data: bytes, path: Path) -> tuple[array, int]:
    path.write_bytes(data)
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        frames = handle.readframes(handle.getnframes())
    samples = array("h")
    samples.frombytes(frames)
    return samples, rate


def _peak(samples: array, rate: int, at_seconds: float, width: float = 0.1) -> int:
    start = int(at_seconds * rate)
    end = min(len(samples), start + int(width * rate))
    return max((abs(value) for value in samples[start:end]), default=0)


def _record_question(
    mixer: QuestionAudioMixer,
    clock: FakeClock,
    *,
    question_id: str,
    question_number: int,
    mic_at: float,
) -> None:
    mixer.start_question(question_id, question_number)
    clock.now = mic_at
    mixer.add_mic(_tone(0.25, 16000, 1000), 16000)
    clock.now = mic_at + 0.9
    mixer.tts_started()
    mixer.tts_audio(_tone(0.25, 24000, 2000), 24000)
    clock.now = mic_at + 1.2
    mixer.tts_stopped()


def test_each_question_is_its_own_file_with_both_voices(tmp_path):
    storage = FakeObjectStorage()
    clock = FakeClock()
    completed = []

    async def on_status(result) -> None:
        completed.append((result.question_number, result.status))

    mixer = QuestionAudioMixer(
        session_id="ses-test",
        storage=storage,
        spool_dir=tmp_path / "spool",
        upload_timeout_s=2,
        on_status=on_status,
        clock=clock,
    )

    async def run() -> None:
        _record_question(
            mixer, clock, question_id="qst-1", question_number=1, mic_at=0.0
        )
        _record_question(
            mixer, clock, question_id="qst-2", question_number=2, mic_at=5.0
        )
        await mixer.finalize()

    asyncio.run(run())

    assert len(storage.files) == 2
    first_key = next(key for key in storage.files if "q01-" in key)
    second_key = next(key for key in storage.files if "q02-" in key)
    assert first_key.endswith("-mix.wav")
    assert second_key.endswith("-mix.wav")

    samples, rate = _read_wav(storage.files[first_key], tmp_path / "first.wav")
    assert rate == 16000
    # Mic tone starts near 0.0 s; the tutor reply is placed where playback
    # starts now that the browser streams the clip from its first chunk (0.9 s),
    # not where generation finished (1.2 s).
    assert _peak(samples, rate, 0.02) >= 900
    assert _peak(samples, rate, 0.92) >= 1500
    # The gap between the two turns is silence, not a compressed track.
    assert _peak(samples, rate, 0.5) == 0

    assert sorted(completed) == [
        (1, "stored"),
        (1, "uploading"),
        (2, "stored"),
        (2, "uploading"),
    ]


def test_a_short_question_does_not_upload_an_empty_file(tmp_path):
    storage = FakeObjectStorage()
    clock = FakeClock()
    mixer = QuestionAudioMixer(
        session_id="ses-test",
        storage=storage,
        spool_dir=tmp_path / "spool",
        clock=clock,
    )

    async def run() -> None:
        mixer.start_question("qst-empty", 1)
        await mixer.finalize()

    asyncio.run(run())
    assert storage.files == {}
