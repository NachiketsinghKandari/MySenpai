from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TEST_DB = ROOT / "data" / "test_mysenpai.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["SEED_DEMO"] = "true"
os.environ["VOICE_PROVIDER"] = "browser"
os.environ["STT_PROVIDER"] = "browser"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256-signing"

import pytest
from fastapi.testclient import TestClient

from app.main import app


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
