from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.settings import Settings
from app.platform.object_storage import (
    LocalObjectStorage,
    audio_key,
    build_object_storage,
    object_key,
)


def test_audio_key_is_date_partitioned():
    key = audio_key(
        "ses-1",
        "aud-2",
        now=datetime(2026, 11, 29, tzinfo=UTC),
    )
    assert key == "audio/sessions/2026/11/ses-1/aud-2.wav"


def test_audio_key_uses_the_ist_day_not_the_utc_day():
    """A 20:00 UTC recording belongs to the next IST day and month."""
    key = audio_key(
        "ses-1",
        "aud-2",
        now=datetime(2026, 11, 30, 20, 0, tzinfo=UTC),
    )
    assert key == "audio/sessions/2026/12/ses-1/aud-2.wav"


def test_object_key_rejects_traversal_and_empty_keys():
    with pytest.raises(ValueError):
        object_key("audio", "..", "escape.wav")
    with pytest.raises(ValueError):
        object_key("")


@pytest.mark.asyncio
async def test_local_storage_round_trip(tmp_path):
    storage = LocalObjectStorage(tmp_path)
    source = tmp_path / "source.bin"
    source.write_bytes(b"mysenpai")

    key = "notes/usr-1/note-1.txt"
    await storage.put_file(key, source, content_type="text/plain")

    stored = storage.local_path(key)
    assert stored is not None
    assert stored.read_bytes() == b"mysenpai"

    await storage.delete(key)
    assert storage.local_path(key) is None


def test_auto_uses_local_when_r2_is_not_configured(tmp_path):
    settings = Settings(
        _env_file=None,
        object_storage="auto",
        storage_local_dir=str(tmp_path),
        r2_account_id=None,
        r2_access_key_id=None,
        r2_secret_access_key=None,
    )
    storage = build_object_storage(settings)
    assert storage.backend == "local"


def test_r2_is_selected_when_configured(tmp_path):
    from app.platform.object_storage import AutoObjectStorage, R2ObjectStorage

    settings = Settings(
        _env_file=None,
        object_storage="auto",
        storage_local_dir=str(tmp_path),
        r2_account_id="account",
        r2_access_key_id="key",
        r2_secret_access_key="secret",
        r2_bucket="bucket",
    )
    storage = build_object_storage(settings)
    # `backend == "auto"` only names the wrapper. The regression this test
    # exists to catch is R2 silently becoming the fallback or disappearing.
    assert isinstance(storage, AutoObjectStorage)
    assert isinstance(storage.primary, R2ObjectStorage)
    assert isinstance(storage.fallback, LocalObjectStorage)
    assert settings.r2_endpoint_url == "https://account.r2.cloudflarestorage.com"


class _FailingStorage:
    backend = "failing"
    enabled = True

    def __init__(self) -> None:
        self.calls = 0

    async def put_file(self, key, path, content_type="application/octet-stream"):
        self.calls += 1
        raise RuntimeError("R2 is down")

    async def delete(self, key):
        self.calls += 1
        raise RuntimeError("R2 is down")

    def local_path(self, key):
        return None

    def presigned_get_url(self, key, expires_s=3600):
        return None

    def presigned_put_url(self, key, content_type, expires_s=900):
        return None


@pytest.mark.asyncio
async def test_auto_keeps_a_local_copy_when_r2_fails(tmp_path):
    from app.platform.object_storage import AutoObjectStorage

    primary = _FailingStorage()
    fallback = LocalObjectStorage(tmp_path / "fallback")
    storage = AutoObjectStorage(primary, fallback)
    source = tmp_path / "source.bin"
    source.write_bytes(b"lesson")

    await storage.put_file("notes/usr-1/note-1.bin", source)

    assert primary.calls == 1
    stored = storage.local_path("notes/usr-1/note-1.bin")
    assert stored is not None
    assert stored.read_bytes() == b"lesson"


def test_r2_presigned_urls_cover_notes(tmp_path):
    settings = Settings(
        _env_file=None,
        object_storage="r2",
        storage_local_dir=str(tmp_path),
        r2_account_id="account",
        r2_access_key_id="key",
        r2_secret_access_key="secret",
        r2_bucket="mysenpai-storage",
    )
    storage = build_object_storage(settings)

    upload = storage.presigned_put_url("notes/usr-1/note-1.md", "text/markdown")
    download = storage.presigned_get_url("notes/usr-1/note-1.md")

    assert upload and "mysenpai-storage" in upload and "note-1.md" in upload
    assert "X-Amz-Signature" in upload
    assert download and "mysenpai-storage" in download

