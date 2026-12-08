from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.database_models import TTSAsset, new_id
from app.voice.speech_assets import asset_key

API_ROOT = Path(__file__).resolve().parents[1]


def _run_prune(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "app.prewarm_audio", *args],
        cwd=API_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def _summary(result: subprocess.CompletedProcess[str]) -> dict:
    assert result.returncode == 0, result.stderr
    # The command prints exactly one JSON summary; keep warnings/logs out of it.
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_prune_cli_is_dry_by_default(tmp_path):
    """`--prune --dry-run` reports and deletes nothing; `--prune` applies."""
    db_path = tmp_path / "cli.db"
    storage_dir = tmp_path / "storage"
    database_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    stale_key = "f" * 40
    object_key = asset_key(stale_key)
    object_path = storage_dir / "objects" / object_key
    object_path.parent.mkdir(parents=True, exist_ok=True)
    object_path.write_bytes(b"stale wav")
    with factory() as db:
        row = TTSAsset(
            id=new_id("tts"),
            cache_key=stale_key,
            text="A line from an older voice.",
            language="en",
            voice="voice",
            model="model",
            pace=1.0,
            object_key=object_key,
            storage_backend="local",
            media_type="audio/wav",
            sample_rate=24000,
            duration_ms=1000,
            byte_size=4321,
            words={},
            marks_source="envelope-v1",
            marks_schema=2,
            status="ready",
        )
        db.add(row)
        db.commit()
        row_id = row.id

    env = dict(os.environ)
    env.update(
        {
            "DATABASE_URL": database_url,
            "TURSO_DATABASE_URL": "",
            "TURSO_AUTH_TOKEN": "",
            "OBJECT_STORAGE": "local",
            "STORAGE_LOCAL_DIR": str(storage_dir),
            "SARVAM_API_KEY": "",
            "SEED_DEMO": "false",
            "APP_ENV": "test",
        }
    )

    # `--prune` ignores `--chapter` and compiles nothing.
    dry = _run_prune(env, "--prune", "--dry-run", "--chapter", "chp-ignored")
    assert _summary(dry) == {
        "rows": 1,
        "stale": 1,
        "deleted": 0,
        "objects": 0,
        "bytes": 4321,
        "dry_run": True,
    }
    with factory() as db:
        assert db.get(TTSAsset, row_id) is not None
    assert object_path.is_file()

    applied = _run_prune(env, "--prune")
    assert _summary(applied) == {
        "rows": 1,
        "stale": 1,
        "deleted": 1,
        "objects": 1,
        "bytes": 4321,
        "dry_run": False,
    }
    with factory() as db:
        assert db.scalar(select(TTSAsset)) is None
    assert not object_path.exists()
    engine.dispose()
