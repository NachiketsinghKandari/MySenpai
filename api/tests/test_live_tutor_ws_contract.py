"""Contract for the one production voice socket.

These tests pin authentication, ownership, origin and browser-fallback
admission on the same Pipecat route the realtime providers use.
"""

from __future__ import annotations

import inspect
from uuid import uuid4

from app.providers import registry
from app.providers.sarvam import streaming_tts as live_tts
from app.routers import live_tutor_ws


def test_live_tutor_sarvam_classes_are_not_defined_in_router():
    """Recovery and cache composition live in the provider, not the router."""
    source = inspect.getsource(live_tutor_ws)
    assert "class RecoveringSarvamTTSService" not in source
    assert "class CachedSarvamTTSService" not in source
    # The router asks the registry for a service instead of branching on the
    # provider name; the class itself lives under providers/sarvam.
    assert live_tutor_ws.build_live_tts is registry.build_live_tts
    assert not hasattr(live_tutor_ws, "CachedSarvamTTSService")
    assert live_tts.CachedSarvamTTSService.__name__ == "CachedSarvamTTSService"


def _create_session(client, headers) -> str:
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert created.status_code == 200, created.text
    return created.json()["session_id"]


def _error(socket) -> dict:
    message = socket.receive_json()
    assert message["type"] == "error", message
    return message


def test_live_tutor_ws_requires_a_token(client, auth):
    session_id = _create_session(
        client, {"Authorization": f"Bearer {auth['access_token']}"}
    )
    with client.websocket_connect(
        f"/ws/pipecat/sessions/{session_id}"
    ) as socket:
        assert _error(socket)["message"] == "Sign in first."


def test_live_tutor_ws_rejects_an_invalid_token(client, auth):
    session_id = _create_session(
        client, {"Authorization": f"Bearer {auth['access_token']}"}
    )
    with client.websocket_connect(
        f"/ws/pipecat/sessions/{session_id}?token=not-a-token"
    ) as socket:
        assert _error(socket)["message"] == "Sign in first."


def test_live_tutor_ws_rejects_another_students_session(client, auth):
    session_id = _create_session(
        client, {"Authorization": f"Bearer {auth['access_token']}"}
    )
    handle = uuid4().hex[:8]
    registered = client.post(
        "/api/auth/register",
        json={
            "name": f"Other {handle}",
            "email": f"other.{handle}@example.com",
            "password": "mysenpai123",
            "role": "student",
            "class_level": "Class 7",
        },
    )
    assert registered.status_code == 201, registered.text
    other = registered.json()["access_token"]

    with client.websocket_connect(
        f"/ws/pipecat/sessions/{session_id}?token={other}"
    ) as socket:
        assert _error(socket)["message"] == "Session not found."


def test_live_tutor_ws_rejects_a_foreign_origin(client, auth):
    session_id = _create_session(
        client, {"Authorization": f"Bearer {auth['access_token']}"}
    )
    with client.websocket_connect(
        f"/ws/pipecat/sessions/{session_id}?token={auth['access_token']}",
        headers={"origin": "https://evil.example.com"},
    ) as socket:
        assert _error(socket)["message"] == (
            "This page is not allowed to open a voice session."
        )


def test_live_tutor_ws_accepts_browser_providers(client, auth):
    """Keyless mode runs on the same socket, with text instead of media."""
    session_id = _create_session(
        client, {"Authorization": f"Bearer {auth['access_token']}"}
    )
    with client.websocket_connect(
        f"/ws/pipecat/sessions/{session_id}?token={auth['access_token']}"
    ) as socket:
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        assert ready["voice_provider"] == "browser"
        assert ready["stt_provider"] == "browser"
