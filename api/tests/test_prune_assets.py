from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.settings import Settings
from app.database import Base
from app.database_models import TTSAsset, new_id
from app.voice.speech_assets import asset_key, cache_key, prune_assets


class PruneStorage:
    """A small object store that records deletes."""

    backend = "fake"
    enabled = True

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.deleted: list[str] = []

    def write(self, key: str, data: bytes = b"wav") -> None:
        self.objects[key] = data

    async def put_file(self, key, path, content_type="audio/wav"):
        self.objects[key] = Path(path).read_bytes()

    async def get_bytes(self, key):
        return self.objects.get(key)

    async def exists(self, key):
        return key in self.objects

    async def delete(self, key):
        self.objects.pop(key, None)
        self.deleted.append(key)

    def local_path(self, key):
        return None

    def presigned_get_url(self, key, expires_s=3600):
        return None

    def presigned_put_url(self, key, content_type, expires_s=900):
        return None


@pytest.fixture
def session_factory(monkeypatch, tmp_path):
    """A throw-away SQLite database, so prune never touches the shared test DB."""
    engine = create_engine(f"sqlite:///{(tmp_path / 'prune.db').as_posix()}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr("app.voice.speech_assets.SessionLocal", factory)
    yield factory
    engine.dispose()


def _add_row(
    factory,
    *,
    text: str,
    key: str,
    object_key: str,
    byte_size: int,
    language: str = "en",
) -> TTSAsset:
    with factory() as db:
        row = TTSAsset(
            id=new_id("tts"),
            cache_key=key,
            text=text,
            language=language,
            voice="voice",
            model="model",
            pace=1.0,
            object_key=object_key,
            storage_backend="fake",
            media_type="audio/wav",
            sample_rate=24000,
            duration_ms=1000,
            byte_size=byte_size,
            words={},
            marks_source="envelope-v1",
            marks_schema=2,
            status="ready",
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return row


def _add_current(factory, storage: PruneStorage, settings: Settings, text: str, *, byte_size=800):
    key = cache_key(text, "en", settings)
    object_key = asset_key(key)
    storage.write(object_key)
    row = _add_row(factory, text=text, key=key, object_key=object_key, byte_size=byte_size)
    return row, object_key


def _add_stale(factory, storage: PruneStorage, settings: Settings, text: str, *, byte_size: int):
    """A row compiled under an older pace; the current settings cannot read it."""
    old_settings = Settings(_env_file=None, sarvam_tts_pace=0.9)
    key = cache_key(text, "en", old_settings)
    object_key = asset_key(key)
    assert key != cache_key(text, "en", settings)
    storage.write(object_key)
    row = _add_row(factory, text=text, key=key, object_key=object_key, byte_size=byte_size)
    return row, object_key


@pytest.mark.asyncio
async def test_prune_dry_run_then_apply_removes_only_stale_rows(session_factory):
    settings = Settings(_env_file=None)
    storage = PruneStorage()
    current, current_object = _add_current(session_factory, storage, settings, "Current line.")
    stale, stale_object = _add_stale(
        session_factory, storage, settings, "An older take.", byte_size=1234
    )

    dry = await prune_assets(settings, storage, dry_run=True)
    assert dry == {
        "rows": 2,
        "stale": 1,
        "deleted": 0,
        "objects": 0,
        "bytes": 1234,
        "dry_run": True,
    }
    with session_factory() as db:
        assert db.get(TTSAsset, current.id) is not None
        assert db.get(TTSAsset, stale.id) is not None
    assert stale_object in storage.objects
    assert storage.deleted == []

    applied = await prune_assets(settings, storage, dry_run=False)
    assert applied == {
        "rows": 2,
        "stale": 1,
        "deleted": 1,
        "objects": 1,
        "bytes": 1234,
        "dry_run": False,
    }
    with session_factory() as db:
        assert db.get(TTSAsset, stale.id) is None
        assert db.get(TTSAsset, current.id) is not None
    assert stale_object not in storage.objects
    assert current_object in storage.objects
    assert storage.deleted == [stale_object]


@pytest.mark.asyncio
async def test_prune_deletes_the_row_before_its_object(session_factory):
    settings = Settings(_env_file=None)

    class CheckingStorage(PruneStorage):
        async def delete(self, key):
            with session_factory() as db:
                assert db.get(TTSAsset, stale.id) is None
            await super().delete(key)

    storage = CheckingStorage()
    stale, stale_object = _add_stale(
        session_factory, storage, settings, "Delete me first.", byte_size=321
    )

    report = await prune_assets(settings, storage, dry_run=False)

    assert report["deleted"] == 1
    assert report["objects"] == 1
    assert stale_object not in storage.objects


@pytest.mark.asyncio
async def test_prune_keeps_current_row(session_factory):
    settings = Settings(_env_file=None)
    storage = PruneStorage()
    current, current_object = _add_current(
        session_factory, storage, settings, "Still current.", byte_size=900
    )

    report = await prune_assets(settings, storage, dry_run=False)

    assert report["rows"] == 1
    assert report["stale"] == 0
    assert report["deleted"] == 0
    assert report["bytes"] == 0
    with session_factory() as db:
        assert db.get(TTSAsset, current.id) is not None
    assert current_object in storage.objects
    assert storage.deleted == []


@pytest.mark.asyncio
async def test_prune_is_idempotent(session_factory):
    settings = Settings(_env_file=None)
    storage = PruneStorage()
    _add_current(session_factory, storage, settings, "Current line.")
    _add_stale(session_factory, storage, settings, "Old line.", byte_size=400)

    first = await prune_assets(settings, storage, dry_run=False)
    assert first["deleted"] == 1
    second = await prune_assets(settings, storage, dry_run=False)

    assert second == {
        "rows": 1,
        "stale": 0,
        "deleted": 0,
        "objects": 0,
        "bytes": 0,
        "dry_run": False,
    }
    assert len(storage.deleted) == 1


@pytest.mark.asyncio
async def test_prune_reports_bytes(session_factory):
    settings = Settings(_env_file=None)
    storage = PruneStorage()
    _add_stale(session_factory, storage, settings, "Old line one.", byte_size=500)
    _add_stale(session_factory, storage, settings, "Old line two.", byte_size=700)

    dry = await prune_assets(settings, storage, dry_run=True)
    assert dry["stale"] == 2
    assert dry["deleted"] == 0
    assert dry["bytes"] == 1200

    applied = await prune_assets(settings, storage, dry_run=False)
    assert applied["deleted"] == 2
    assert applied["objects"] == 2
    assert applied["bytes"] == 1200
