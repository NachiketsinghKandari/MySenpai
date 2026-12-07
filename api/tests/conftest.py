from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TEST_DB = ROOT / "data" / "test_mysenpai.db"
if TEST_DB.exists():
    TEST_DB.unlink()

TEST_STORAGE = ROOT / "data" / "test_storage"
if TEST_STORAGE.exists():
    shutil.rmtree(TEST_STORAGE)

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["TURSO_DATABASE_URL"] = ""
os.environ["TURSO_AUTH_TOKEN"] = ""
os.environ["SEED_DEMO"] = "true"
os.environ["VOICE_PROVIDER"] = "browser"
os.environ["STT_PROVIDER"] = "browser"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256-signing"
os.environ["OBJECT_STORAGE"] = "local"
os.environ["STORAGE_LOCAL_DIR"] = TEST_STORAGE.as_posix()
os.environ["AUDIO_RECORDING_ENABLED"] = "true"
# Tests must not read the developer's api/.env. The shared .env holds a
# production APP_ENV, live provider keys, a real LLM endpoint and a VAD
# override; a test that silently uses any of them is neither hermetic nor
# reproducible. Settings constructed inside a test should also pass
# ``_env_file=None`` so the same rule holds there.
os.environ["APP_ENV"] = "test"
os.environ["WEB_ORIGIN"] = "http://localhost:5173"
os.environ["ALLOWED_ORIGINS"] = "http://localhost:5173,http://127.0.0.1:5173"
os.environ["ALLOWED_ORIGIN_REGEX"] = ""
os.environ["VAD_PROVIDER"] = "silero"
os.environ["SARVAM_API_KEY"] = ""
os.environ["DEEPGRAM_API_KEY"] = ""
os.environ["LLM_BASE_URL"] = ""
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_VISION_MODEL"] = ""
os.environ["LLM_HEADERS"] = ""
os.environ["SEMANTIC_GRADER_ENABLED"] = "false"
os.environ["REGISTER_RATE_LIMIT"] = "30"
os.environ["LOGIN_RATE_LIMIT"] = "10"
os.environ["JOIN_RATE_LIMIT"] = "10"
os.environ["RATE_LIMIT_WINDOW_SECONDS"] = "600"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ratelimit import reset_rate_limits


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    """The limiter is process-global; each test starts with empty windows."""
    reset_rate_limits()
    yield


@pytest.fixture(autouse=True)
def _close_leftover_sessions():
    """The client and DB are session-scoped; do not let one test's open
    session become the next test's "existing" session.

    ``POST /api/sessions`` reuses an active session for the same student and
    chapter. Without this, a test that opens a session but does not end it
    changes the starting point of every later test.
    """
    from sqlalchemy import update
    from sqlalchemy.exc import OperationalError

    from app.db import SessionLocal
    from app.models import LearningSession

    try:
        with SessionLocal() as db:
            db.execute(
                update(LearningSession)
                .where(LearningSession.status == "active")
                .values(status="completed")
            )
            db.commit()
    except OperationalError:
        # A pure unit test may run before the app lifespan has created tables.
        pass
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def auth(client: TestClient):
    response = client.post(
        "/api/auth/login",
        json={"email": "aryan@mysenpai.app", "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture(scope="session")
def headers(auth):
    return {"Authorization": f"Bearer {auth['access_token']}"}
