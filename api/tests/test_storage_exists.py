from __future__ import annotations

import pytest
from botocore.exceptions import ClientError

from app.settings import Settings
from app.platform.object_storage import (
    AutoObjectStorage,
    LocalObjectStorage,
    NoopObjectStorage,
    R2ObjectStorage,
)


class ExistsOnlyStorage:
    backend = "fake"
    enabled = True

    def __init__(self, result: bool) -> None:
        self.result = result
        self.calls: list[str] = []

    async def exists(self, key: str) -> bool:
        self.calls.append(key)
        return self.result


class HeadClient:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.keys: list[str] = []

    def head_object(self, **kwargs):
        self.keys.append(kwargs["Key"])
        if self.error is not None:
            raise self.error
        return {"ContentLength": 1}


def _r2(tmp_path) -> R2ObjectStorage:
    settings = Settings(
        _env_file=None,
        object_storage="r2",
        storage_local_dir=str(tmp_path),
        r2_account_id="account",
        r2_access_key_id="key",
        r2_secret_access_key="secret",
        r2_bucket="bucket",
    )
    return R2ObjectStorage(settings)


def _client_error(code: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": "head failed"}}, "HeadObject")


@pytest.mark.asyncio
async def test_local_exists_tracks_the_file(tmp_path):
    storage = LocalObjectStorage(tmp_path)
    source = tmp_path / "clip.wav"
    source.write_bytes(b"RIFF")

    assert await storage.exists("tts/aa/clip.wav") is False

    await storage.put_file("tts/aa/clip.wav", source)
    assert await storage.exists("tts/aa/clip.wav") is True

    await storage.delete("tts/aa/clip.wav")
    assert await storage.exists("tts/aa/clip.wav") is False


@pytest.mark.asyncio
async def test_noop_exists_is_always_false():
    storage = NoopObjectStorage()
    assert await storage.exists("tts/aa/clip.wav") is False


@pytest.mark.asyncio
async def test_auto_exists_checks_primary_then_fallback():
    primary = ExistsOnlyStorage(False)
    fallback = ExistsOnlyStorage(True)
    storage = AutoObjectStorage(primary, fallback)

    assert await storage.exists("tts/aa/clip.wav") is True
    assert primary.calls == ["tts/aa/clip.wav"]
    assert fallback.calls == ["tts/aa/clip.wav"]


@pytest.mark.asyncio
async def test_auto_exists_short_circuits_on_primary():
    primary = ExistsOnlyStorage(True)
    fallback = ExistsOnlyStorage(False)
    storage = AutoObjectStorage(primary, fallback)

    assert await storage.exists("tts/aa/clip.wav") is True
    assert fallback.calls == []


@pytest.mark.asyncio
async def test_s3_404_maps_to_false(tmp_path):
    storage = _r2(tmp_path)
    client = HeadClient(_client_error("404"))
    storage._client = client

    assert await storage.exists("tts/aa/missing.wav") is False
    assert client.keys == ["tts/aa/missing.wav"]


@pytest.mark.asyncio
async def test_s3_nosuchkey_maps_to_false(tmp_path):
    storage = _r2(tmp_path)
    storage._client = HeadClient(_client_error("NoSuchKey"))

    assert await storage.exists("tts/aa/missing.wav") is False


@pytest.mark.asyncio
async def test_s3_success_is_true(tmp_path):
    storage = _r2(tmp_path)
    storage._client = HeadClient()

    assert await storage.exists("tts/aa/present.wav") is True


@pytest.mark.asyncio
async def test_s3_other_errors_propagate(tmp_path):
    storage = _r2(tmp_path)
    storage._client = HeadClient(_client_error("AccessDenied"))

    with pytest.raises(ClientError):
        await storage.exists("tts/aa/present.wav")
