from __future__ import annotations

import asyncio
import math
import struct
import wave
from array import array
from pathlib import Path

from app.services.session_recorder import QuestionAudioMixer


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakeStorage:
    backend = "test"
    enabled = True

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def put_file(self, key: str, path: Path, content_type: str = "audio/wav") -> None:
        self.files[key] = Path(path).read_bytes()

    async def delete(self, key: str) -> None:
        self.files.pop(key, None)

    def local_path(self, key: str) -> Path | None:
        return None

    def presigned_get_url(self, key: str, expires_s: int = 3600) -> str | None:
        return None

    def presigned_put_url(self, key: str, content_type: str, expires_s: int = 900):
        return None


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
    storage = FakeStorage()
    clock = FakeClock()
    completed = []

    async def on_complete(result) -> None:
        completed.append(result)

    mixer = QuestionAudioMixer(
        session_id="ses-test",
        storage=storage,
        spool_dir=tmp_path / "spool",
        upload_timeout_s=2,
        on_complete=on_complete,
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

    assert sorted(item.question_number for item in completed) == [1, 2]
    assert {item.question_id for item in completed} == {"qst-1", "qst-2"}
    assert all(math.isfinite(item.duration_ms) for item in completed)


def test_a_short_question_does_not_upload_an_empty_file(tmp_path):
    storage = FakeStorage()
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
