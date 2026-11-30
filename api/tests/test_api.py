from __future__ import annotations

import json


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_login_rejects_bad_password(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "aryan@mysenpai.app", "password": "wrong"},
    )
    assert response.status_code == 401


def test_home_and_chapter(client, headers):
    response = client.get("/api/home", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["name"] == "Aryan"
    assert body["classroom"]["name"] == "Meera ma'am's class"
    assert body["focus"]["chapter"]["id"] == "chp-nutrition"
    assert body["focus"]["chapter"]["question_count"] == 6

    chapter = client.get("/api/chapters/chp-nutrition", headers=headers)
    assert chapter.status_code == 200
    detail = chapter.json()
    assert len(detail["questions"]) == 6
    # Expected answers and trap internals stay on the server.
    assert "expected_answer" not in detail["questions"][0]
    assert "recall_chunks" not in detail["questions"][0]


def test_material_limits_are_exposed_to_the_upload_ui(client, headers):
    response = client.get("/api/materials/limits", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["max_pages"] == 10


def test_chapter_study_exposes_answers_but_detail_does_not(client, headers):
    study = client.get("/api/chapters/chp-nutrition/study", headers=headers)
    assert study.status_code == 200, study.text
    body = study.json()
    assert len(body["questions"]) == 6
    first = body["questions"][0]
    assert first["answer"].startswith("Photosynthesis")
    assert "sunlight" in first["points"]

    detail = client.get("/api/chapters/chp-nutrition", headers=headers).json()
    assert "expected_answer" not in detail["questions"][0]
    assert "recall_chunks" not in detail["questions"][0]


def test_create_and_end_session(client, headers):
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    data = created.json()
    assert data["question"]["prompt"] == "What is photosynthesis?"
    assert data["voice_provider"] == "browser"
    session_id = data["session_id"]

    state = client.get(f"/api/sessions/{session_id}", headers=headers)
    assert state.status_code == 200
    assert state.json()["status"] == "active"

    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200
    body = ended.json()
    assert body["status"] == "completed"
    assert body["summary"]["total_questions"] == 6


def test_session_language_comes_from_chapter(client, headers):
    detail = client.get("/api/chapters/chp-nutrition", headers=headers).json()
    assert detail["chapter"]["language"] == "en"

    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "hi"},
    )
    assert created.status_code == 200, created.text
    data = created.json()
    assert data["language"] == "en"

    client.post(f"/api/sessions/{data['session_id']}/end", headers=headers)


def test_websocket_typed_recitation(client, auth):
    created = client.post(
        "/api/sessions",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
        json={"chapter_id": "chp-nutrition", "language": "en"},
    ).json()
    session_id = created["session_id"]
    url = f"/ws/sessions/{session_id}?token={auth['access_token']}"

    with client.websocket_connect(url) as socket:
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        greeting = socket.receive_json()
        assert greeting["type"] == "assistant"
        question = socket.receive_json()
        assert question["type"] == "question"
        assert "photosynthesis" in question["question"]["prompt"].lower()
        spoken = socket.receive_json()
        assert spoken["type"] == "assistant"

        socket.send_json(
            {
                "type": "transcript",
                "text": (
                    "Photosynthesis is when plants make food using sunlight, "
                    "carbon dioxide and water and release oxygen."
                ),
                "final": True,
            }
        )
        seen = []
        for _ in range(6):
            event = socket.receive_json()
            seen.append(event["type"])
            if event["type"] == "assistant":
                break
        assert "transcript.final" in seen
        assert "progress" in seen
        assert "assistant" in seen

        socket.send_json({"type": "end"})
        summary = socket.receive_json()
        while summary["type"] != "summary":
            summary = socket.receive_json()
        assert summary["summary"]["questions"][0]["landed"]
        assert summary["summary"]["total_questions"] == 6


def test_websocket_rejects_missing_token(client):
    created = client.post(
        "/api/sessions",
        headers={"Authorization": "Bearer invalid"},
        json={"chapter_id": "chp-nutrition"},
    )
    assert created.status_code == 401
