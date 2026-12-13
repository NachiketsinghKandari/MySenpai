"""Shared test factories.

Every Settings built in a test must opt out of the developer's ``api/.env``.
Keeping the base here also stops the provider tests from drifting apart.
"""

from __future__ import annotations

import array
import math
import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient

from app.seed import DEMO_PASSWORD, HINDI_QUESTIONS, MARATHI_QUESTIONS, QUESTIONS
from app.settings import Settings
from app.voice.speech_assets import SAMPLE_RATE

SEEDED_QUESTIONS = {"en": QUESTIONS, "hi": HINDI_QUESTIONS, "mr": MARATHI_QUESTIONS}


def settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "_env_file": None,
        "sarvam_api_key": "sarvam-test",
        "deepgram_api_key": "deepgram-test",
        "voice_provider": "auto",
        "tts_provider": None,
        "tts_provider_en": None,
        "tts_provider_hi": None,
        "tts_provider_hinglish": None,
        "tts_provider_mr": None,
        "stt_provider": "auto",
        "stt_provider_en": None,
        "stt_provider_hi": None,
        "stt_provider_hinglish": None,
        "stt_provider_mr": None,
        "sarvam_tts_model": "bulbul:v4-flash",
        "sarvam_tts_speaker": "fallback_speaker",
        "sarvam_tts_language": "xx-IN",
        "sarvam_tts_pace": 1.2,
        "sarvam_tts_pace_indic": 1.0,
        "deepgram_tts_speed": 1.2,
        "deepgram_tts_speed_indic": 1.0,
    }
    base.update(overrides)
    return Settings(**base)


def llm_settings(**overrides: Any) -> Settings:
    """Settings whose LLM endpoint is configured, with no real service."""
    base: dict[str, Any] = {
        "llm_base_url": "https://llm.test",
        "llm_api_key": "llm-test-key",
    }
    base.update(overrides)
    ready = settings(**base)
    assert ready.llm_ready
    return ready


def login(client: TestClient, email: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
    """Sign in a seeded user and return the bearer headers."""
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def register(
    client: TestClient,
    role: str,
    *,
    name: str | None = None,
    email: str | None = None,
    **extra: Any,
) -> tuple[dict[str, str], dict]:
    """Create a throwaway account and return its headers and user body."""
    handle = uuid4().hex[:8]
    response = client.post(
        "/api/auth/register",
        json={
            "name": name or f"{role.title()} {handle}",
            "email": email or f"{role}.{handle}@example.com",
            "password": DEMO_PASSWORD,
            "role": role,
            "class_level": "Class 7" if role == "student" else None,
            **extra,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def seeded_question(
    language: str = "en", *, data: dict | None = None, **overrides: Any
) -> SimpleNamespace:
    """A production seed question in the attribute shape the tutor reads."""
    data = data or SEEDED_QUESTIONS[language][0]
    fields: dict[str, Any] = {
        "id": data["id"],
        "kind": data.get("kind", "recall"),
        "prompt": data.get("prompt", ""),
        "prompt_hi": data.get("prompt_hi"),
        "prompt_hinglish": data.get("prompt_hinglish"),
        "prompt_mr": data.get("prompt_mr"),
        "hint": data.get("hint", ""),
        "hint_hi": data.get("hint_hi"),
        "hint_hinglish": data.get("hint_hinglish"),
        "hint_mr": data.get("hint_mr"),
        "follow_up": data.get("follow_up"),
        "expected_answer": data["expected_answer"],
        "recall_chunks": data["recall_chunks"],
        "traps": data.get("traps", []),
    }
    fields.update(overrides)
    return SimpleNamespace(**fields)


def tone(seconds: float) -> array.array:
    """A 190 Hz sine burst: the voiced run the word timer anchors on."""
    count = int(SAMPLE_RATE * seconds)
    return array.array(
        "h",
        [
            int(11000 * math.sin(2 * math.pi * 190 * index / SAMPLE_RATE))
            for index in range(count)
        ],
    )


class FakeObjectStorage:
    """Object storage for tests: in memory, or a directory when rooted."""

    backend = "fake"
    enabled = True

    def __init__(self, root: Path | None = None, fail: bool = False) -> None:
        self.root = root
        self.fail = fail
        self.files: dict[str, bytes] = {}

    async def put_file(self, key: str, path: Path, content_type: str = "audio/wav") -> None:
        if self.fail:
            raise RuntimeError("upload failed")
        if self.root is None:
            self.files[key] = Path(path).read_bytes()
            return
        target = self.root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)

    async def delete(self, key: str) -> None:
        if self.root is None:
            self.files.pop(key, None)
            return
        (self.root / key).unlink(missing_ok=True)

    def local_path(self, key: str) -> Path | None:
        if self.root is None:
            return None
        target = self.root / key
        return target if target.is_file() else None

    def presigned_get_url(self, key: str, expires_s: int = 3600) -> str | None:
        return None

    def presigned_put_url(
        self, key: str, content_type: str, expires_s: int = 900
    ) -> str | None:
        return None
