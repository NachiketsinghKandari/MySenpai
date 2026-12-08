from __future__ import annotations

import asyncio
import wave
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.database_models import SessionAudio, new_id
from app.platform.object_storage import audio_key, get_object_storage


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


def _store_audio(
    session_id: str,
    tmp_path,
    *,
    track: str = "mic",
    question_number: int | None = None,
    duration_ms: int = 250,
) -> str:
    recording_id = new_id("aud")
    key = audio_key(
        session_id,
        recording_id,
        track=track,
        question_number=question_number,
    )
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
                duration_ms=duration_ms,
                sample_rate=16000,
                status="stored",
                track=track,
                question_number=question_number,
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
    payload = state.json()
    audio = payload["audio"]
    assert audio["duration_ms"] == 250
    assert audio["url"] == f"/api/sessions/{session_id}/audio/{audio['id']}"
    assert [segment["id"] for segment in payload["audio_segments"]] == [audio["id"]]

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


def test_a_question_mix_wins_over_the_single_track_recordings(client, headers, tmp_path):
    session_id = _create_session(client, headers)
    _store_audio(session_id, tmp_path, track="mic")
    _store_audio(session_id, tmp_path, track="assistant")
    _store_audio(session_id, tmp_path, track="mix", question_number=2)
    _store_audio(session_id, tmp_path, track="mix", question_number=1)

    payload = client.get(f"/api/sessions/{session_id}", headers=headers).json()
    audio = payload["audio"]
    assert audio["track"] == "mix"
    assert audio["question_number"] == 1
    assert audio["label"] == "Question 1"

    mixes = [item for item in payload["audio_segments"] if item["track"] == "mix"]
    assert [item["question_number"] for item in mixes] == [1, 2]
    # The continuous tracks come after the question mixes.
    assert payload["audio_segments"][-1]["track"] in {"mic", "assistant"}


def test_audio_keys_name_the_question_and_track():
    mic = audio_key("ses-test", "aud-1")
    assert mic.endswith("/aud-1.wav")
    assistant = audio_key("ses-test", "aud-1", track="assistant")
    assert assistant.endswith("/aud-1-assistant.wav")
    mix = audio_key("ses-test", "aud-1", track="mix", question_number=3)
    assert mix.endswith("/q03-aud-1-mix.wav")


def test_audio_accepts_the_access_token_in_the_query_for_audio_elements(client, headers, tmp_path):
    session_id = _create_session(client, headers)
    _store_audio(session_id, tmp_path, track="mix", question_number=1)
    payload = client.get(f"/api/sessions/{session_id}", headers=headers).json()
    segment = payload["audio_segments"][0]
    token = headers["Authorization"].removeprefix("Bearer ")

    response = client.get(f"{segment['url']}?token={token}")
    assert response.status_code == 200
    assert response.content[:4] == b"RIFF"
