"""Access contracts the suite described but did not actually exercise.

These are privacy rules, not CRUD smoke tests: a teacher who cannot see a
chapter must not read the recitation, and a removed student must lose that
visibility immediately.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import jwt

from app.settings import get_settings
from app.database import SessionLocal
from app.database_models import SessionAudio, new_id


def _login(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _register(client, role: str):
    handle = uuid4().hex[:8]
    response = client.post(
        "/api/auth/register",
        json={
            "name": f"Access {role} {handle}",
            "email": f"access.{handle}@example.com",
            "password": "mysenpai123",
            "role": role,
            "class_level": "Class 7" if role == "student" else None,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def _finished_session(client, headers: dict[str, str]) -> str:
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text
    return session_id


def test_a_removed_student_loses_teacher_session_visibility(client):
    meera = _login(client, "meera@mysenpai.app")
    aryan = _login(client, "aryan@mysenpai.app")
    session_id = _finished_session(client, aryan)

    assert (
        client.get(f"/api/teacher/sessions/{session_id}", headers=meera).status_code
        == 200
    )

    removed = client.delete(
        "/api/teacher/classes/cls-7b/students/usr-aryan", headers=meera
    )
    assert removed.status_code == 200, removed.text
    try:
        assert (
            client.get(
                f"/api/teacher/sessions/{session_id}", headers=meera
            ).status_code
            == 404
        )
    finally:
        restored = client.post(
            "/api/teacher/classes/cls-7b/students",
            headers=meera,
            json={"email": "aryan@mysenpai.app"},
        )
        assert restored.status_code in {201, 409}, restored.text


def test_another_teacher_cannot_write_to_a_class(client):
    owner, _ = _register(client, "teacher")
    other, _ = _register(client, "teacher")
    _student, student_user = _register(client, "student")

    classroom = client.post(
        "/api/teacher/classes",
        headers=owner,
        json={"name": "Owned class", "class_level": "Class 7", "subject": "Science"},
    )
    assert classroom.status_code == 201, classroom.text
    classroom_id = classroom.json()["classroom"]["id"]

    added = client.post(
        f"/api/teacher/classes/{classroom_id}/students",
        headers=owner,
        json={"email": student_user["email"]},
    )
    assert added.status_code == 201, added.text

    assert (
        client.post(
            f"/api/teacher/classes/{classroom_id}/students",
            headers=other,
            json={"email": student_user["email"]},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/teacher/classes/{classroom_id}/students/{student_user['id']}",
            headers=other,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/teacher/classes/{classroom_id}/assignments",
            headers=other,
            json={"chapter_id": "chp-nutrition", "title": "Hijack"},
        ).status_code
        == 404
    )

    # The owner still sees the student.
    assert (
        client.get(f"/api/teacher/classes/{classroom_id}", headers=owner).status_code
        == 200
    )


def test_a_student_cannot_stream_another_students_audio(client):
    aryan = _login(client, "aryan@mysenpai.app")
    other, _ = _register(client, "student")
    session_id = _finished_session(client, aryan)

    key = f"audio/sessions/2026/12/{session_id}/aud-contract.wav"
    local = Path(get_settings().storage_local_dir) / "objects" / key
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_bytes(b"RIFF" + b"\x00" * 40)
    with SessionLocal() as db:
        db.add(
            SessionAudio(
                id=new_id("aud"),
                session_id=session_id,
                object_key=key,
                status="stored",
                track="mic",
                duration_ms=250,
                sample_rate=16000,
                byte_size=local.stat().st_size,
            )
        )
        db.commit()

    assert (
        client.get(f"/api/sessions/{session_id}/audio", headers=aryan).status_code
        == 200
    )
    assert (
        client.get(f"/api/sessions/{session_id}/audio", headers=other).status_code
        == 404
    )


def test_an_expired_or_foreign_token_is_rejected(client):
    settings = get_settings()
    now = datetime.now(UTC)
    expired = jwt.encode(
        {
            "sub": "usr-aryan",
            "role": "student",
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    foreign = jwt.encode(
        {
            "sub": "usr-aryan",
            "role": "student",
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        "a-different-secret-that-is-long-enough-for-hs256",
        algorithm="HS256",
    )
    for token in (expired, foreign):
        assert client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
        ).status_code == 401
