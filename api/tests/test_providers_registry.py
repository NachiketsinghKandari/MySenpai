"""The provider registry is the only place a provider is chosen."""

from __future__ import annotations

import pytest

from app.settings import VoiceConfigError
from app.providers.contracts import SttRequest, TtsRequest
from app.providers.registry import (
    READBACK_TTS,
    build_live_stt,
    build_live_tts,
    build_readback_tts,
)
from factories import settings as _settings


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
