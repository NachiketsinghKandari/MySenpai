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

# A pristine copy of the seeded database. Each test starts from this file, so
# a row created by one test is gone before the next one runs.
TEST_DB_BASELINE = ROOT / "data" / "test_mysenpai.baseline.db"
if TEST_DB_BASELINE.exists():
    TEST_DB_BASELINE.unlink()

TEST_STORAGE = ROOT / "data" / "test_storage"
shutil.rmtree(TEST_STORAGE, ignore_errors=True)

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
from factories import login
from fastapi.testclient import TestClient

from app.main import app
from app.rate_limit import reset_rate_limits


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    """The limiter is process-global; each test starts with empty windows."""
    reset_rate_limits()
    yield


@pytest.fixture(scope="session", autouse=True)
def _seeded_database():
    """Build the schema and demo rows once, then freeze a pristine copy.

    ``client`` also does this in the app lifespan, but not every test asks for
    the client. Running it once here keeps the restore fixture below from
    depending on test ordering.
    """
    from app.database import engine, init_db
    from app.seed import seed_demo_data

    init_db()
    seed_demo_data()
    # Close pooled connections before copying the file; a live handle could
    # otherwise keep a partial page cache.
    engine.dispose()
    shutil.copyfile(TEST_DB, TEST_DB_BASELINE)
    yield
    TEST_DB_BASELINE.unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def _pristine_database(_seeded_database):
    """Give every test the same seeded database.

    The suite used to share one SQLite file for the whole session and only
    closed leftover active sessions between tests. That hid ordering bugs: a
    test could pass because an earlier test had created the row it read, and a
    failed cleanup changed the next test's starting point. Restoring a small
    baseline file is cheap and makes each test independent.
    """
    from app.database import engine

    engine.dispose()
    shutil.copyfile(TEST_DB_BASELINE, TEST_DB)
    # Objects are as much test state as rows. The local storage backend is a
    # directory, and a clip left by one test must not satisfy another's lookup.
    shutil.rmtree(TEST_STORAGE, ignore_errors=True)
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


@pytest.fixture(scope="session")
def teacher_headers(client: TestClient):
    return login(client, "meera@mysenpai.app")


@pytest.fixture(scope="session")
def lata_headers(client: TestClient):
    return login(client, "lata@mysenpai.app")
