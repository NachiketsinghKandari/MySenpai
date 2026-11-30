from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.config import Settings
from app.services.object_storage import (
    LocalObjectStorage,
    audio_key,
    build_object_storage,
    object_key,
)


def test_audio_key_is_date_partitioned():
    key = audio_key(
        "ses-1",
        "aud-2",
        now=datetime(2026, 11, 29, tzinfo=timezone.utc),
    )
    assert key == "audio/sessions/2026/11/ses-1/aud-2.wav"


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
    assert storage.backend == "auto"
    assert settings.r2_endpoint_url == "https://account.r2.cloudflarestorage.com"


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

