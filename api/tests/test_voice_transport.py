"""Both voice sockets share the same Origin policy, and the browser path
uses stored clips before paying for a live synthesis."""

from __future__ import annotations

import base64
from types import SimpleNamespace

import pytest

from app.settings import get_settings
from app.routers.browser_voice_ws import VoiceRunner
from app.core.session_cost import SessionLedger


def _create_session(client, headers) -> tuple[str, str]:
    response = client.post(
        "/api/sessions",
        headers=headers,
        json={"chapter_id": "chp-nutrition", "language": "en"},
    )
    assert response.status_code == 200, response.text
    return response.json()["session_id"], headers["Authorization"].removeprefix("Bearer ")


@pytest.mark.parametrize("path", ["/ws/sessions", "/ws/pipecat/sessions"])
def test_voice_sockets_reject_a_foreign_origin(client, headers, path):
    session_id, token = _create_session(client, headers)
    url = f"{path}/{session_id}?token={token}"
    with client.websocket_connect(url, headers={"origin": "https://evil.example.com"}) as socket:
        message = socket.receive_json()
    assert message["type"] == "error"
    assert "not allowed" in message["message"]


async def test_browser_voice_prefers_a_cached_clip(monkeypatch):
    class FakeTTS:
        async def synthesize(self, *args, **kwargs):
            raise AssertionError("live synthesis ran despite a cached clip")

    class FakeClip:
        def to_wav(self) -> bytes:
            return b"RIFF-cached"

    async def fake_lookup(text, language, settings):
        return FakeClip()

    monkeypatch.setattr("app.routers.browser_voice_ws.lookup_clip", fake_lookup)

    runner = object.__new__(VoiceRunner)
    runner.tts = FakeTTS()
    runner.settings = get_settings()
    runner.session = SimpleNamespace(language="en")
    runner.generation = 0
    runner.ledger = SessionLedger()
    runner._turn = lambda *args, **kwargs: None
    runner._commit = lambda: None
    sent = []

    async def send(payload):
        sent.append(payload)

    runner.send = send

    await runner.speak("hello")

    assert sent[0]["audio"] == base64.b64encode(b"RIFF-cached").decode("ascii")
    assert sent[0]["mime"] == "audio/wav"
    assert runner.ledger.tts_cached_chars == 5
    assert runner.ledger.tts_live_chars == 0
