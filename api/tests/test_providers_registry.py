"""The provider registry is the only place a provider is chosen."""

from __future__ import annotations

import pytest

from app.settings import Settings, VoiceConfigError
from app.providers.contracts import SttRequest, TtsRequest
from app.providers.registry import (
    LIVE_STT,
    LIVE_TTS,
    READBACK_TTS,
    build_live_stt,
    build_live_tts,
    build_readback_tts,
)


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        sarvam_api_key="sarvam-test",
        deepgram_api_key="deepgram-test",
    )


def test_live_registry_covers_every_configured_provider():
    assert set(LIVE_STT) == {"sarvam", "deepgram"}
    assert set(LIVE_TTS) == {"sarvam"}
    assert set(READBACK_TTS) == {"sarvam", "deepgram"}


def test_each_registered_builder_constructs_a_live_service():
    settings = _settings()
    for provider in LIVE_STT:
        stt = build_live_stt(
            provider, SttRequest(language="mr", settings=settings)
        )
        assert stt is not None
    tts = build_live_tts(
        "sarvam", TtsRequest(language="mr", settings=settings)
    )
    assert tts is not None


def test_an_unregistered_provider_is_a_config_error():
    settings = _settings()
    with pytest.raises(VoiceConfigError):
        build_live_stt("browser", SttRequest(language="en", settings=settings))
    with pytest.raises(VoiceConfigError):
        build_live_tts("deepgram", TtsRequest(language="en", settings=settings))


def test_readback_adapters_share_one_contract():
    settings = _settings()
    for provider in READBACK_TTS:
        voice = build_readback_tts(provider, settings)
        assert voice.media_type.startswith("audio/")
        assert isinstance(voice.cacheable, bool)
        assert callable(voice.synthesize)
        assert callable(voice.stream)


def test_an_unregistered_readback_provider_is_a_config_error():
    with pytest.raises(VoiceConfigError):
        build_readback_tts("browser", _settings())


def test_provider_errors_share_one_base():
    from app.providers.contracts import ProviderError
    from app.providers.deepgram.readback_tts import DeepgramTTSError
    from app.providers.sarvam.errors import SarvamError

    assert issubclass(SarvamError, ProviderError)
    assert issubclass(DeepgramTTSError, ProviderError)
