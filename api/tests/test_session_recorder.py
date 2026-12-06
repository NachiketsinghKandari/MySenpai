from __future__ import annotations

import shutil
import wave
from array import array
from pathlib import Path

import pytest

from app.services.session_recorder import (
    QuestionAudioMixer,
    RecordedAudio,
    SessionAudioRecorder,
)


class FakeStorage:
    backend = "fake"
    enabled = True

    def __init__(self, root: Path, *, fail: bool = False) -> None:
        self.root = root
        self.fail = fail

    async def put_file(self, key: str, path: Path, content_type: str = "audio/wav") -> None:
        if self.fail:
            raise RuntimeError("upload failed")
        target = self.root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)

    async def delete(self, key: str) -> None:
        (self.root / key).unlink(missing_ok=True)

    def local_path(self, key: str) -> Path | None:
        target = self.root / key
        return target if target.is_file() else None

    def presigned_get_url(self, key: str, expires_s: int = 3600) -> str | None:
        return None


@pytest.mark.asyncio
async def test_recorder_writes_wav_and_uploads(tmp_path):
    storage = FakeStorage(tmp_path / "objects")
    completed: list[RecordedAudio] = []

    async def on_complete(result: RecordedAudio) -> None:
        completed.append(result)

    recorder = SessionAudioRecorder(
        session_id="ses-test",
        storage=storage,
        spool_dir=tmp_path / "spool",
        on_complete=on_complete,
    )

    # 8,000 samples at 16 kHz = 0.5 s of mono PCM16.
    recorder._write(b"\x00\x01" * 8000, 16000)
    result = await recorder.finalize()

    assert result is not None
    assert result.status == "stored"
    assert result.duration_ms == 500
    assert result.byte_size == 16044
    assert completed == [result]

    stored = storage.local_path(result.object_key)
    assert stored is not None
    with wave.open(str(stored), "rb") as handle:
        assert handle.getnchannels() == 1
        assert handle.getsampwidth() == 2
        assert handle.getframerate() == 16000
        assert handle.getnframes() == 8000

    assert not recorder.path.exists()


@pytest.mark.asyncio
async def test_failed_upload_is_kept_for_retry(tmp_path):
    storage = FakeStorage(tmp_path / "objects", fail=True)
    recorder = SessionAudioRecorder(
        session_id="ses-test",
        storage=storage,
        spool_dir=tmp_path / "spool",
    )

    recorder._write(b"\x00\x01" * 1600, 16000)
    result = await recorder.finalize()

    assert result is not None
    assert result.status == "pending"
    pending = tmp_path / "pending" / recorder.path.name
    assert pending.is_file()
    assert recorder.path == pending


@pytest.mark.asyncio
async def test_empty_recording_produces_no_object(tmp_path):
    storage = FakeStorage(tmp_path / "objects")
    recorder = SessionAudioRecorder(
        session_id="ses-test",
        storage=storage,
        spool_dir=tmp_path / "spool",
    )

    result = await recorder.finalize()

    assert result is None
    assert not recorder.path.exists()
    assert not any((tmp_path / "objects").rglob("*.wav"))


def _mixer(tmp_path, now: list[float]) -> QuestionAudioMixer:
    return QuestionAudioMixer(
        session_id="ses-test",
        storage=FakeStorage(tmp_path / "objects"),
        spool_dir=tmp_path / "spool",
        clock=lambda: now[0],
    )


def test_back_to_back_tts_clips_are_mixed_in_playback_order(tmp_path):
    now = [0.0]
    mixer = _mixer(tmp_path, now)
    mixer.start_question("q-1", 1)

    # Half a second of tutor audio. Generation finishes well before playback,
    # so the next clip is pushed while this one is still being heard.
    clip_a = array("h", [1000] * 8000)
    clip_b = array("h", [2000] * 1600)

    now[0] = 0.1
    mixer.tts_started()
    mixer.tts_audio(clip_a.tobytes(), 16000)

    # A second clip starts before the first one stopped. The first must be
    # flushed, not overwritten.
    now[0] = 0.2
    mixer.tts_started()
    mixer.tts_audio(clip_b.tobytes(), 16000)

    now[0] = 0.3
    mixer.tts_stopped()

    pcm = mixer._segment.pcm
    assert pcm[1600 : 1600 + len(clip_a)] == clip_a
    # The browser queues clip_b after clip_a, so the recording must too. Placing
    # it at its 0.2 s push time would stack the two tutor lines on top of each
    # other for 0.4 s.
    assert pcm[9600 : 9600 + len(clip_b)] == clip_b


@pytest.mark.asyncio
async def test_tts_clip_started_before_boundary_stays_in_previous_segment(
    tmp_path, monkeypatch
):
    now = [0.0]
    mixer = _mixer(tmp_path, now)
    sealed = []

    async def fake_finish(segment):
        sealed.append(segment)

    monkeypatch.setattr(mixer, "_finish_segment", fake_finish)

    mixer.start_question("q-1", 1)
    clip = array("h", [1000] * 8)

    now[0] = 0.1
    mixer.tts_started()
    mixer.tts_audio(clip.tobytes(), 16000)

    # The question changes while the clip is still in flight. The partial clip
    # belongs to q-1 and must be flushed there before the segment is sealed.
    now[0] = 0.2
    mixer.start_question("q-2", 2)

    # A late TTSStopped must not append to the sealed segment or the new one.
    now[0] = 0.3
    mixer.tts_stopped()

    assert 1000 not in mixer._segment.pcm

    await mixer.finalize()

    assert len(sealed) == 1
    previous = sealed[0]
    assert previous.question_id == "q-1"
    assert previous.pcm[1600:1608] == clip
