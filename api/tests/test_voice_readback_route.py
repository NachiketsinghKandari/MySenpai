"""The read-back route joins the Sarvam policy and the stored-speech cache.

The route is the only live surface that can serve a compiled clip and the only
one that synthesizes on a miss. These tests run the real route against the real
local storage and SQLite, and pin the boundary: a stored clip is served with no
provider call; a miss synthesizes exactly once.
"""

from __future__ import annotations

import array
import asyncio
import tempfile
from pathlib import Path
from typing import Any

from sqlalchemy import delete

from app.settings import Settings
from app.database import SessionLocal
from app.database_models import TTSAsset, new_id
from app.routers import voice_readback as voice_router
from app.platform.object_storage import get_object_storage
from app.providers.sarvam import SarvamError, SarvamTTS
from app.voice.speech_assets import (
    SAMPLE_RATE,
    asset_key,
    cache_key,
    encode_wav,
)
from app.voice.word_marks import text_sha256

HINDI_TEXT = "सूरज पूरब से उगता है"
MISS_TEXT = "यह पंक्ति अभी तक संकलित नहीं है"


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        sarvam_api_key="readback-test",
        sarvam_tts_speaker="aparna_en_edtech",
        sarvam_tts_language="en-IN",
        sarvam_tts_pace=1.2,
        sarvam_tts_pace_indic=1.0,
    )


def _legacy(words: list[str], duration_ms: int) -> list[dict[str, Any]]:
    step = duration_ms // len(words)
    return [
        {"i": index, "w": word, "s": index * step, "e": (index + 1) * step}
        for index, word in enumerate(words)
    ]


def _clip_parts(settings: Settings, text: str, language: str = "hi") -> tuple[str, str]:
    key = cache_key(text, language, settings)
    return key, asset_key(key)


def _delete_clip(settings: Settings, text: str, language: str = "hi") -> None:
    key, object_key = _clip_parts(settings, text, language)
    with SessionLocal() as db:
        db.execute(delete(TTSAsset).where(TTSAsset.cache_key == key))
        db.commit()
    asyncio.run(get_object_storage().delete(object_key))


def _store_clip(settings: Settings, text: str, *, duration_ms: int = 1600) -> bytes:
    """Store one ready row plus its object, mirroring the compiler's output."""
    key, object_key = _clip_parts(settings, text)
    samples = array.array("h", [6000] * int(SAMPLE_RATE * duration_ms / 1000))
    wav = encode_wav(samples, SAMPLE_RATE)
    storage = get_object_storage()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "clip.wav"
        path.write_bytes(wav)
        asyncio.run(storage.put_file(object_key, path, "audio/wav"))

    with SessionLocal() as db:
        db.execute(delete(TTSAsset).where(TTSAsset.cache_key == key))
        db.add(
            TTSAsset(
                id=new_id("tts"),
                cache_key=key,
                text=text,
                language="hi",
                voice="aparna_hi_customer",
                model="bulbul:v4-flash",
                pace=1.0,
                object_key=object_key,
                storage_backend=storage.backend,
                media_type="audio/wav",
                sample_rate=SAMPLE_RATE,
                duration_ms=0,  # deliberately stale: the PCM is the authority
                byte_size=len(wav),
                words=_legacy(text.split(), duration_ms),
                marks_source="envelope-v1",
                marks_schema=1,
                status="ready",
            )
        )
        db.commit()
    return wav


def test_readback_serves_a_stored_clip_without_synthesis(client, headers, monkeypatch):
    settings = _settings()
    wav = _store_clip(settings, HINDI_TEXT)
    synth_calls: list[tuple[str, str]] = []

    async def fake_synthesize(_self, text, language="en", **kwargs):
        synth_calls.append((text, language))
        raise AssertionError("a stored clip must not reach the provider")

    monkeypatch.setattr(voice_router, "get_settings", lambda: settings)
    monkeypatch.setattr(SarvamTTS, "synthesize", fake_synthesize)
    try:
        first = client.get(
            "/api/voice/tts",
            params={"text": HINDI_TEXT, "language": "hi"},
            headers=headers,
        )
        assert first.status_code == 200, first.text
        assert first.headers["content-type"] == "audio/wav"
        assert first.headers["etag"] == f'"{text_sha256(HINDI_TEXT)}"'
        assert first.content == wav
        assert synth_calls == []

        cached = client.get(
            "/api/voice/tts",
            params={"text": HINDI_TEXT, "language": "hi"},
            headers={**headers, "If-None-Match": first.headers["etag"]},
        )
        assert cached.status_code == 304
        assert synth_calls == []
    finally:
        _delete_clip(settings, HINDI_TEXT)


def test_readback_hides_provider_error_detail(client, headers, monkeypatch):
    settings = _settings()
    _delete_clip(settings, MISS_TEXT)

    async def fake_synthesize(_self, text, language="en", **kwargs):
        raise SarvamError(
            "Sarvam TTS failed 401 at https://api.sarvam.ai/text-to-speech: "
            "invalid key sk-live-secret"
        )

    monkeypatch.setattr(voice_router, "get_settings", lambda: settings)
    monkeypatch.setattr(SarvamTTS, "synthesize", fake_synthesize)
    try:
        response = client.get(
            "/api/voice/tts",
            params={"text": MISS_TEXT, "language": "hi"},
            headers=headers,
        )
        assert response.status_code == 502
        assert response.json()["detail"] == "The read-back voice is unavailable."
        assert "sk-live-secret" not in response.text
        assert "api.sarvam.ai" not in response.text
    finally:
        _delete_clip(settings, MISS_TEXT)


def test_readback_synthesizes_once_on_a_miss(client, headers, monkeypatch):
    settings = _settings()
    _delete_clip(settings, MISS_TEXT)
    synth_calls: list[tuple[str, str]] = []

    async def fake_synthesize(_self, text, language="en", **kwargs):
        synth_calls.append((text, language))
        return b"fake-audio", "audio/mpeg"

    monkeypatch.setattr(voice_router, "get_settings", lambda: settings)
    monkeypatch.setattr(SarvamTTS, "synthesize", fake_synthesize)
    try:
        response = client.get(
            "/api/voice/tts",
            params={"text": MISS_TEXT, "language": "hi"},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "audio/mpeg"
        assert response.content == b"fake-audio"
        assert synth_calls == [(MISS_TEXT, "hi")]
    finally:
        _delete_clip(settings, MISS_TEXT)
