from __future__ import annotations


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["db"] == "ok"


def test_config_hides_provider_errors_outside_local_environments(client, monkeypatch):
    from app import main as main_module

    class StubSettings:
        sarvam_ready = True
        sarvam_stt_ready = True
        deepgram_ready = True

        def __init__(self, app_env: str) -> None:
            self.app_env = app_env

        @property
        def is_local(self) -> bool:
            return self.app_env in {"", "dev", "test", "local"}

        def voice_routing(self) -> dict:
            return {
                "tts": "sarvam",
                "tts_by_language": {"en": "sarvam"},
                "stt": {"en": "sarvam"},
                "choice": {"tts": "sarvam", "stt": "sarvam"},
                "vad": "silero",
            }

        def voice_config_errors(self) -> list[str]:
            return ["SARVAM_API_KEY is empty (sk-live-secret)"]

    monkeypatch.setattr(main_module, "settings", StubSettings("production"))
    assert client.get("/api/config").json()["errors"] == []

    monkeypatch.setattr(main_module, "settings", StubSettings("dev"))
    errors = client.get("/api/config").json()["errors"]
    assert errors == ["SARVAM_API_KEY is empty (sk-live-secret)"]


def test_health_fails_when_the_database_is_unreachable(client, monkeypatch):
    from app import main as main_module

    class BrokenSession:
        def __enter__(self):
            raise RuntimeError("database is down")

        def __exit__(self, *exc_info):
            return False

    monkeypatch.setattr(main_module, "SessionLocal", BrokenSession)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["ok"] is False
    assert response.json()["db"] == "unavailable"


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
    assert response.json()["max_pages"] == 60


def test_home_recent_session_is_the_card_shape(client, headers):
    """Home must not pay for progress/audio it never renders."""
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    ended = client.post(f"/api/sessions/{session_id}/end", headers=headers)
    assert ended.status_code == 200, ended.text

    body = client.get("/api/home", headers=headers).json()
    recent = body["recent_sessions"][0]
    assert recent["session_id"] == session_id
    assert recent["chapter"]["id"] == "chp-nutrition"
    assert recent["summary"]["total_questions"] == 6
    assert "progress" not in recent
    assert "audio_segments" not in recent
    assert "cost" not in recent
    # Exact resume position rides along as one int (Home labels it).
    assert recent["current_question_index"] == 0


def test_session_creation_rejects_an_unknown_language(client, headers):
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "klingon"},
    )
    assert created.status_code == 422, created.text


def test_chapter_study_exposes_answers_but_detail_does_not(client, headers):
    study = client.get("/api/chapters/chp-nutrition/study", headers=headers)
    assert study.status_code == 200, study.text
    body = study.json()
    assert len(body["questions"]) == 6
    first = body["questions"][0]
    assert first["answer"].startswith("Photosynthesis")
    assert any("sunlight" in point for point in first["points"])

    detail = client.get("/api/chapters/chp-nutrition", headers=headers).json()
    assert "expected_answer" not in detail["questions"][0]
    assert "recall_chunks" not in detail["questions"][0]


def test_chapter_study_points_are_answer_words_not_grading_labels(client, headers):
    from app.seed import QUESTIONS
    from app.tutor.text_utils import normalize

    study = client.get("/api/chapters/chp-nutrition/study", headers=headers).json()
    stomata = next(q for q in study["questions"] if q["id"] == "q-stomata")
    data = next(q for q in QUESTIONS if q["id"] == "q-stomata")
    answer = normalize(data["expected_answer"])
    assert stomata["points"]
    for point in stomata["points"]:
        assert normalize(point) in answer, point
    assert "carbon dioxide goes in" in stomata["points"]
    assert "carbon dioxide in" not in stomata["points"]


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
    url = f"/ws/pipecat/sessions/{session_id}?token={auth['access_token']}"

    with client.websocket_connect(url) as socket:
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        socket.send_json({"type": "ready"})
        question = socket.receive_json()
        assert question["type"] == "question"
        assert "photosynthesis" in question["question"]["prompt"].lower()
        spoken = socket.receive_json()
        assert spoken["type"] == "assistant"

        socket.send_json(
            {
                "type": "transcript",
                "text": (
                    "Plants use sunlight, carbon dioxide and water to make food "
                    "and release oxygen."
                ),
                "final": True,
            }
        )
        events = []
        for _ in range(8):
            event = socket.receive_json()
            events.append(event)
            if event["type"] == "assistant":
                break
        seen = [event["type"] for event in events]
        assert "transcript.final" in seen
        assert "progress" in seen
        assert "assistant" in seen
        # A full, correct answer gets a verdict, not a misconception
        # correction or a second prompt. The old test only checked that *an*
        # assistant event arrived, so a false trap passed it.
        assert "trap" not in seen
        assert seen.index("transcript.final") < seen.index("progress") < seen.index("assistant")
        progress_event = next(event for event in events if event["type"] == "progress")
        chunks = progress_event["progress"]["chunks"]
        assert chunks, "the live rail needs one entry per point"
        assert {chunk["state"] for chunk in chunks} == {"correct"}
        assert all(chunk["text"] for chunk in chunks)
        assert events[-1]["text"].strip()
        # A complete answer within budget is read back by the tutor as a
        # show reveal (full answer, no read-back), then the session moves on
        # once playback is acknowledged.
        assert "answer.reveal" in seen
        assert seen.index("answer.reveal") < seen.index("assistant")
        reveal = next(event for event in events if event["type"] == "answer.reveal")
        assert reveal["mode"] == "show"
        assert reveal["reveal_id"]
        assert events[-1]["text"] == reveal["answer"]
        assert "say the whole answer" not in events[-1]["text"].lower()

        socket.send_json(
            {
                "type": "playback.done",
                "question_id": reveal["question_id"],
                "reveal_id": reveal["reveal_id"],
                "reason": "ended",
            }
        )
        next_question = None
        for _ in range(12):
            event = socket.receive_json()
            if event["type"] == "question" and "photosynthesis" not in event[
                "question"
            ]["prompt"].lower():
                next_question = event
                break
        assert next_question is not None, "show reveal ack did not advance"

        socket.send_json({"type": "end"})
        summary = socket.receive_json()
        while summary["type"] != "summary":
            summary = socket.receive_json()
        assert summary["summary"]["questions"][0]["landed"]
        assert summary["summary"]["total_questions"] == 6


def test_websocket_short_prefix_continues_the_model_answer(client, auth):
    created = client.post(
        "/api/sessions",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]

    url = f"/ws/pipecat/sessions/{session_id}?token={auth['access_token']}"
    with client.websocket_connect(url) as socket:
        assert socket.receive_json()["type"] == "ready"
        socket.send_json({"type": "ready"})
        assert socket.receive_json()["type"] == "question"
        assert socket.receive_json()["type"] == "assistant"

        socket.send_json(
            {
                "type": "transcript",
                "text": "Photosynthesis is the process",
                "final": True,
                "source": "typed",
            }
        )
        events = []
        for _ in range(20):
            event = socket.receive_json()
            events.append(event)
            if event["type"] == "assistant":
                break
        assert events[-1]["type"] == "assistant"
        from types import SimpleNamespace

        from app.seed import QUESTIONS
        from app.tutor.pedagogy.continuation import expected_continuation

        data = next(q for q in QUESTIONS if q["id"] == "q-photosynthesis")
        q = SimpleNamespace(
            expected_answer=data["expected_answer"],
            recall_chunks=data["recall_chunks"],
        )
        assert events[-1]["text"] == expected_continuation(
            q, "Photosynthesis is the process"
        )
        socket.send_json({"type": "end"})
        while socket.receive_json()["type"] != "summary":
            pass


def test_websocket_two_missing_answer_reveals_before_it_speaks(client, auth):
    """The live completion contract: 4/6 landed speaks with a reveal card."""
    from app.seed import QUESTIONS

    created = client.post(
        "/api/sessions",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    data = next(question for question in QUESTIONS if question["id"] == "q-photosynthesis")

    url = f"/ws/pipecat/sessions/{session_id}?token={auth['access_token']}"
    with client.websocket_connect(url) as socket:
        assert socket.receive_json()["type"] == "ready"
        socket.send_json({"type": "ready"})
        assert socket.receive_json()["type"] == "question"
        assert socket.receive_json()["type"] == "assistant"

        socket.send_json(
            {
                "type": "transcript",
                "text": (
                    "Make their make their own food. "
                    "Using carbon dioxide, water, sunlight."
                ),
                "final": True,
                "source": "typed",
            }
        )
        for _ in range(12):
            if socket.receive_json()["type"] == "assistant":
                break

        stall_texts = (
            "I am still thinking about it",
            "It is on the tip of my tongue",
            "Something like that",
        )
        revealed: list[dict] = []
        for text in stall_texts:
            socket.send_json(
                {
                    "type": "transcript",
                    "text": text,
                    "final": True,
                    "source": "typed",
                }
            )
            events = []
            for _ in range(12):
                event = socket.receive_json()
                events.append(event)
                if event["type"] == "assistant":
                    break
            if any(event["type"] == "answer.reveal" for event in events):
                revealed = events
                break

        assert revealed, "the ladder never revealed the answer"
        types = [event["type"] for event in revealed]
        assert types.index("answer.reveal") < types.index("assistant")
        reveal = next(event for event in revealed if event["type"] == "answer.reveal")
        assert reveal["answer"] == data["expected_answer"]
        # Cap-spent completions always reveal in say (practice) mode.
        assert reveal["mode"] == "say"
        assert reveal["reveal_id"]
        spoken = [
            event["text"]
            for event in revealed
            if event["type"] == "assistant" and event.get("text")
        ]
        assert data["expected_answer"] not in spoken[:-1], "spoke the model before the reveal"

        socket.send_json({"type": "end"})
        while socket.receive_json()["type"] != "summary":
            pass


def test_websocket_failed_answer_reveals_and_asks_for_a_readback(client, auth):
    """A mostly missing answer models the full answer in readback mode."""
    from app.seed import QUESTIONS

    created = client.post(
        "/api/sessions",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    data = next(question for question in QUESTIONS if question["id"] == "q-photosynthesis")

    url = f"/ws/pipecat/sessions/{session_id}?token={auth['access_token']}"
    with client.websocket_connect(url) as socket:
        assert socket.receive_json()["type"] == "ready"
        socket.send_json({"type": "ready"})
        assert socket.receive_json()["type"] == "question"
        assert socket.receive_json()["type"] == "assistant"

        socket.send_json(
            {
                "type": "transcript",
                "text": (
                    "I think it is a process that helps the plant "
                    "and it is important for life."
                ),
                "final": True,
                "source": "typed",
            }
        )
        events = []
        for _ in range(20):
            event = socket.receive_json()
            events.append(event)
            if event["type"] == "answer.reveal":
                break

        reveal = events[-1]
        assert reveal["type"] == "answer.reveal"
        assert reveal["answer"] == data["expected_answer"]
        assert reveal["mode"] == "say"
        assert reveal["reveal_id"]

        socket.send_json({"type": "end"})
        while socket.receive_json()["type"] != "summary":
            pass


def test_websocket_correct_chlorophyll_answer_does_not_emit_trap(client, auth):
    """The reported regression, exercised through the real browser socket.

    The child's correct answer contains both "chlorophyll" and "food"; the
    old bag-of-words trap matcher treated that as "chlorophyll is food" and
    emitted a correction. A correct answer must get a verdict, not a trap.
    """
    from app.database import SessionLocal
    from app.database_models import LearningSession

    created = client.post(
        "/api/sessions",
        headers={"Authorization": f"Bearer {auth['access_token']}"},
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    session_id = created.json()["session_id"]
    # Start on the chlorophyll question without replaying photosynthesis.
    with SessionLocal() as db:
        session = db.get(LearningSession, session_id)
        assert session is not None
        session.current_question_index = 1
        db.commit()

    url = f"/ws/pipecat/sessions/{session_id}?token={auth['access_token']}"
    with client.websocket_connect(url) as socket:
        assert socket.receive_json()["type"] == "ready"
        socket.send_json({"type": "ready"})
        question = socket.receive_json()
        assert question["type"] == "question"
        assert "chlorophyll" in question["question"]["prompt"].lower()
        assert socket.receive_json()["type"] == "assistant"

        socket.send_json(
            {
                "type": "transcript",
                "text": (
                    "Chlorophyll is the green pigment found in chloroplasts. "
                    "It traps sunlight so the plant can make food."
                ),
                "final": True,
            }
        )
        events = []
        for _ in range(10):
            event = socket.receive_json()
            events.append(event)
            if event["type"] == "assistant":
                break
        types = [event["type"] for event in events]
        assert "trap" not in types
        # A correct answer within budget is shown as a read-aloud reveal;
        # that is success, not a misconception correction.
        assert "answer.reveal" in types
        reveal = next(event for event in events if event["type"] == "answer.reveal")
        assert reveal["mode"] == "show"
        assert "assistant" in types
        assert "say the whole answer" not in events[-1]["text"].lower()
        assert events[-1]["type"] == "assistant"
        assert "not food" not in events[-1]["text"].lower()

        socket.send_json({"type": "end"})
        while socket.receive_json()["type"] != "summary":
            pass
