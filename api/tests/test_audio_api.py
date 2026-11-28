from __future__ import annotations

import asyncio
import wave
from datetime import datetime, timedelta, timezone

from app.db import SessionLocal
from app.models import SessionAudio, new_id
from app.services.object_storage import audio_key, get_object_storage


def _write_wav(path, seconds: float = 0.25, rate: int = 16000) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(b"\x00\x00" * int(rate * seconds))


def _create_session(client, headers) -> str:
    response = client.post(
        "/api/sessions",
        json={"chapter_id": "chp-nutrition", "language": "en"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["session_id"]


def _store_audio(session_id: str, tmp_path) -> str:
    recording_id = new_id("aud")
    key = audio_key(session_id, recording_id)
    source = tmp_path / f"{recording_id}.wav"
    _write_wav(source)

    storage = get_object_storage()
    asyncio.run(storage.put_file(key, source))

    with SessionLocal() as db:
        db.add(
            SessionAudio(
                id=recording_id,
                session_id=session_id,
                object_key=key,
                storage_backend=storage.backend,
                byte_size=source.stat().st_size,
                duration_ms=250,
                sample_rate=16000,
                status="stored",
                expires_at=datetime.now(timezone.utc) + timedelta(days=30),
            )
        )
        db.commit()
    return key


def test_session_audio_is_listed_and_streamed(client, headers, tmp_path):
    session_id = _create_session(client, headers)
    _store_audio(session_id, tmp_path)

    state = client.get(f"/api/sessions/{session_id}", headers=headers)
    assert state.status_code == 200
    audio = state.json()["audio"]
    assert audio["duration_ms"] == 250
    assert audio["url"] == f"/api/sessions/{session_id}/audio"

    response = client.get(audio["url"], headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("audio/wav")
    assert response.content[:4] == b"RIFF"


def test_session_audio_requires_authentication(client, headers, tmp_path):
    session_id = _create_session(client, headers)
    _store_audio(session_id, tmp_path)

    response = client.get(f"/api/sessions/{session_id}/audio")
    assert response.status_code in {401, 403}


def test_session_audio_is_visible_to_the_class_teacher(client, headers, tmp_path):
    session_id = _create_session(client, headers)
    _store_audio(session_id, tmp_path)

    login = client.post(
        "/api/auth/login",
        json={"email": "meera@mysenpai.app", "password": "mysenpai123"},
    )
    assert login.status_code == 200, login.text
    teacher_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = client.get(f"/api/sessions/{session_id}/audio", headers=teacher_headers)
    assert response.status_code == 200
    assert response.content[:4] == b"RIFF"
