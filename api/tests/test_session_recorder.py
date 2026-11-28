from __future__ import annotations

import shutil
import wave
from pathlib import Path

import pytest

from app.services.session_recorder import RecordedAudio, SessionAudioRecorder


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
