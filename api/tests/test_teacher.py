from __future__ import annotations

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.database_models import SessionAudio, new_id


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _finished_session(client: TestClient, student_headers: dict[str, str]) -> str:
    created = client.post(
        "/api/sessions",
        headers=student_headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    ended = client.post(f"/api/sessions/{session_id}/end", headers=student_headers)
    assert ended.status_code == 200, ended.text
    return session_id


def test_teacher_overview_is_scoped_to_the_teacher(client: TestClient):
    headers = _login(client, "meera@mysenpai.app")
    response = client.get("/api/teacher/overview", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["teacher"]["name"] == "Meera Nair"
    assert [room["id"] for room in body["classes"]] == ["cls-7b"]
    assert body["student_count"] == 1
    assert [student["name"] for student in body["students"]] == ["Aryan"]
    assert body["students"][0]["class_id"] == "cls-7b"


def test_students_cannot_open_the_teacher_studio(client: TestClient):
    headers = _login(client, "aryan@mysenpai.app")
    assert client.get("/api/teacher/overview", headers=headers).status_code == 403
    assert (
        client.get("/api/teacher/classes/cls-7b", headers=headers).status_code
        == 403
    )


def test_class_roster_and_assignments(client: TestClient):
    headers = _login(client, "meera@mysenpai.app")
    response = client.get("/api/teacher/classes/cls-7b", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["classroom"]["join_code"] == "SUN-7B-24"
    assert [student["name"] for student in body["students"]] == ["Aryan"]
    assert body["assignments"][0]["chapter_id"] == "chp-nutrition"


def test_teacher_reads_a_students_finished_session(client: TestClient):
    teacher = _login(client, "meera@mysenpai.app")
    student = _login(client, "aryan@mysenpai.app")
    session_id = _finished_session(client, student)

    detail = client.get(f"/api/teacher/sessions/{session_id}", headers=teacher)
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["session"]["student_name"] == "Aryan"
    assert body["session"]["chapter_title"] == "Nutrition in Plants"
    assert body["transcript_available"] is False
    assert len(body["progress"]) == 6

    student_detail = client.get(
        "/api/teacher/students/usr-aryan", headers=teacher
    )
    assert student_detail.status_code == 200, student_detail.text
    session_ids = [row["session_id"] for row in student_detail.json()["sessions"]]
    assert session_id in session_ids


def test_missing_and_unrecorded_media_are_404(client: TestClient):
    teacher = _login(client, "meera@mysenpai.app")
    student = _login(client, "aryan@mysenpai.app")
    assert (
        client.get("/api/teacher/sessions/ses-missing", headers=teacher).status_code
        == 404
    )

    # Use a real session so this 404 is about the missing audio row, not the
    # missing session. The old version used ses-missing for both and never
    # exercised the audio lookup.
    session_id = _finished_session(client, student)
    assert (
        client.get(
            f"/api/teacher/sessions/{session_id}/audio/aud-missing",
            headers=teacher,
        ).status_code
        == 404
    )


def test_audio_requires_a_valid_token(client: TestClient):
    teacher = _login(client, "meera@mysenpai.app")
    student = _login(client, "aryan@mysenpai.app")
    session_id = _finished_session(client, student)
    response = client.get(
        f"/api/teacher/sessions/{session_id}/audio/aud-missing",
        params={"token": "not-a-token"},
    )
    assert response.status_code == 401
    assert (
        client.get(
            f"/api/teacher/sessions/{session_id}/audio/aud-missing",
            headers=teacher,
        ).status_code
        == 404
    )


def test_session_audio_prefers_one_mix_per_question(client: TestClient):
    teacher = _login(client, "meera@mysenpai.app")
    student = _login(client, "aryan@mysenpai.app")
    session_id = _finished_session(client, student)

    with SessionLocal() as db:
        for track, number, duration in (
            ("mic", None, 1000),
            ("assistant", None, 1000),
            ("mix", 1, 600),
            ("mix", 2, 500),
        ):
            db.add(
                SessionAudio(
                    id=new_id("aud"),
                    session_id=session_id,
                    object_key=f"test/{new_id('key')}.wav",
                    status="stored",
                    track=track,
                    question_number=number,
                    duration_ms=duration,
                )
            )
        db.commit()

    detail = client.get(
        f"/api/teacher/sessions/{session_id}", headers=teacher
    ).json()
    assert [part["label"] for part in detail["audio"]] == [
        "Question 1",
        "Question 2",
    ]
    assert detail["session"]["audio_segments"] == 2
    assert detail["session"]["duration_ms"] == 1100
    assert sum(part["duration_ms"] for part in detail["audio"]) == 1100
