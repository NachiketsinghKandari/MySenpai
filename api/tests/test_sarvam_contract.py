"""The Sarvam TTS contract: one request path, two explicit policies.

Live playback and the offline compiler used to own separate copies of the HTTP
call, so a codec, timeout or retry fix could land in one and skip the other.
These tests pin both policies against a fake transport and assert that the
voice identity is chosen in exactly one place.
"""

from __future__ import annotations

import base64
import json
from typing import Any, Self

import pytest

from app.settings import Settings
from app.providers.sarvam import rest_tts as sarvam_tts
from app.providers.sarvam.errors import SarvamError
from app.providers.sarvam.rest_tts import BUILD_TTS, LIVE_TTS, SarvamTTS
from app.voice.voice_catalog import language_code_for, pace_for, voice_for


def _settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "_env_file": None,
        "sarvam_api_key": "sarvam-test",
        "sarvam_tts_model": "bulbul:v4-flash",
        "sarvam_tts_speaker": "aparna_en_edtech",
        "sarvam_tts_language": "en-IN",
        "sarvam_tts_pace": 1.2,
        "sarvam_tts_pace_indic": 1.0,
    }
    base.update(overrides)
    return Settings(**base)


def _audio_body(payload: bytes = b"audio") -> dict[str, list[str]]:
    return {"audios": [base64.b64encode(payload).decode("ascii")]}


class _Response:
    def __init__(self, status_code: int, body: dict | None = None) -> None:
        self.status_code = status_code
        self._body = body if body is not None else {}
        self.text = json.dumps(self._body)

    def json(self) -> dict:
        return self._body


class _FakeClient:
    def __init__(self, responses: list[_Response], calls: list[dict]) -> None:
        self._responses = responses
        self._calls = calls

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc_info) -> bool:
        return False

    async def post(self, url: str, *, headers: dict, json: dict) -> _Response:
        self._calls.append({"url": url, "headers": headers, "json": json})
        return self._responses.pop(0)


def _patch_http(
    monkeypatch: pytest.MonkeyPatch,
    responses: list[_Response],
) -> tuple[list[dict], list[float]]:
    calls: list[dict] = []
    timeouts: list[float] = []

    def factory(*, timeout: float) -> _FakeClient:
        timeouts.append(timeout)
        return _FakeClient(responses, calls)

    monkeypatch.setattr(sarvam_tts.httpx, "AsyncClient", factory)
    return calls, timeouts


def _patch_sleep(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    delays: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        delays.append(seconds)

    monkeypatch.setattr(sarvam_tts.asyncio, "sleep", fake_sleep)
    return delays


async def test_live_payload_is_mp3_22050_30s_no_retry(monkeypatch):
    calls, timeouts = _patch_http(monkeypatch, [_Response(200, _audio_body())])
    delays = _patch_sleep(monkeypatch)

    audio, media_type = await SarvamTTS(_settings()).synthesize("Read this line.", "en")

    assert audio == b"audio"
    assert media_type == "audio/mpeg"
    payload = calls[0]["json"]
    assert payload["output_audio_codec"] == "mp3"
    assert payload["speech_sample_rate"] == 22050
    assert payload["enable_preprocessing"] is True
    assert timeouts == [30.0]
    assert delays == []
    assert len(calls) == 1


async def test_build_payload_is_wav_24000_60s(monkeypatch):
    calls, timeouts = _patch_http(monkeypatch, [_Response(200, _audio_body())])
    delays = _patch_sleep(monkeypatch)

    audio, media_type = await SarvamTTS(_settings()).synthesize(
        "Read this line.", "en", format=BUILD_TTS
    )

    assert audio == b"audio"
    assert media_type == "audio/wav"
    payload = calls[0]["json"]
    assert payload["output_audio_codec"] == "wav"
    assert payload["speech_sample_rate"] == 24000
    assert payload["enable_preprocessing"] is True
    assert timeouts == [60.0]
    assert delays == []


async def test_build_retries_429_then_succeeds(monkeypatch):
    calls, _ = _patch_http(
        monkeypatch,
        [_Response(429, {"message": "slow down"}), _Response(200, _audio_body())],
    )
    delays = _patch_sleep(monkeypatch)

    audio, media_type = await SarvamTTS(_settings()).synthesize(
        "Compile this line.", "en", format=BUILD_TTS
    )

    assert audio == b"audio"
    assert media_type == "audio/wav"
    assert len(calls) == 2
    assert delays == [1.5]


async def test_build_retries_5xx_then_succeeds(monkeypatch):
    calls, _ = _patch_http(
        monkeypatch,
        [
            _Response(503, {"message": "unavailable"}),
            _Response(500, {"message": "server error"}),
            _Response(200, _audio_body(b"second")),
        ],
    )
    delays = _patch_sleep(monkeypatch)

    audio, _media_type = await SarvamTTS(_settings()).synthesize(
        "Compile this line.", "en", format=BUILD_TTS
    )

    assert audio == b"second"
    assert len(calls) == 3
    assert delays == [1.5, 3.0]


async def test_build_gives_up_after_the_retry_budget(monkeypatch):
    calls, _ = _patch_http(monkeypatch, [_Response(503, {"message": "down"})] * 4)
    delays = _patch_sleep(monkeypatch)

    with pytest.raises(SarvamError, match="Sarvam TTS failed"):
        await SarvamTTS(_settings()).synthesize(
            "Compile this line.", "en", format=BUILD_TTS
        )

    assert len(calls) == BUILD_TTS.retries + 1
    assert delays == [1.5, 3.0, 4.5]


async def test_live_does_not_retry_429(monkeypatch):
    calls, _ = _patch_http(monkeypatch, [_Response(429, {"message": "slow down"})])
    delays = _patch_sleep(monkeypatch)

    with pytest.raises(SarvamError, match="Sarvam TTS failed"):
        await SarvamTTS(_settings()).synthesize("Read this line.", "en")

    assert len(calls) == 1
    assert delays == []


async def test_live_and_build_choose_same_voice_language_pace(monkeypatch):
    """The two policies may differ in format, never in who reads the line."""
    calls, _ = _patch_http(
        monkeypatch,
        [_Response(200, _audio_body()), _Response(200, _audio_body())],
    )
    _patch_sleep(monkeypatch)
    settings = _settings()
    tts = SarvamTTS(settings)
    text = "Photosynthesis kya hota hai?"

    await tts.synthesize(text, "hinglish")
    await tts.synthesize(text, "hinglish", format=BUILD_TTS)

    live, build = calls[0]["json"], calls[1]["json"]
    for key in ("model", "speaker", "language_code", "pace"):
        assert live[key] == build[key]

    assert live["speaker"] == voice_for("hinglish", settings.sarvam_tts_speaker)
    assert live["language_code"] == language_code_for(
        "hinglish", settings.sarvam_tts_language
    )
    assert live["pace"] == pace_for("hinglish", settings)


async def test_synthesize_wav_is_a_thin_build_policy_wrapper(monkeypatch):
    from app.voice import speech_assets as tts_assets

    captured: dict[str, Any] = {}

    async def fake_synthesize(self, text, language="en", *, format=LIVE_TTS):
        captured.update(text=text, language=language, format=format)
        return b"wav-bytes", format.media_type

    monkeypatch.setattr(SarvamTTS, "synthesize", fake_synthesize)

    audio = await tts_assets.synthesize_wav("Compile this line.", "mr", _settings())

    assert audio == b"wav-bytes"
    assert captured["text"] == "Compile this line."
    assert captured["language"] == "mr"
    assert captured["format"] is BUILD_TTS


def test_legacy_stt_uses_the_language_profile():
    from app.providers.sarvam.streaming_stt import SarvamSTT

    stt = SarvamSTT.for_language(_settings(), "hinglish")
    url = stt._url()

    assert "language_code=hi-IN" in url
    assert "mode=codemix" in url
