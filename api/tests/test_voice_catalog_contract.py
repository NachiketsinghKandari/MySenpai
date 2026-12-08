"""One catalog decides which voice reads a line, at what language and pace.

The live pipeline, the legacy REST adapter and the asset compiler all import
`app.voice.voice_catalog`. These tests pin that every routable language
resolves through it, so a second map with the same values cannot hide here.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.settings import VOICE_LANGUAGES, Settings
from app.voice import voice_catalog
from app.providers.sarvam import SarvamTTS
from factories import settings as _settings

APP_ROOT = Path(__file__).resolve().parents[1] / "app"


def test_the_catalog_covers_every_routable_language():
    """A routed language without a catalog entry silently gets the fallback."""
    assert set(VOICE_LANGUAGES) <= set(voice_catalog.TTS_VOICES)
    assert set(VOICE_LANGUAGES) <= set(voice_catalog.TTS_LANGUAGES)
    # A voice and its language code are one identity: no half-entry.
    assert voice_catalog.TTS_VOICES.keys() == voice_catalog.TTS_LANGUAGES.keys()


@pytest.mark.parametrize("language", VOICE_LANGUAGES)
def test_every_language_reads_from_the_catalog(language):
    settings = _settings()
    tts = SarvamTTS(settings)

    assert tts.speaker_for(language) == voice_catalog.voice_for(
        language, settings.sarvam_tts_speaker
    )
    assert tts.language_code_for(language) == voice_catalog.language_code_for(
        language, settings.sarvam_tts_language
    )
    assert tts.pace_for(language) == voice_catalog.pace_for(language, settings)


def test_an_unknown_language_uses_the_configured_fallback():
    settings = _settings()
    tts = SarvamTTS(settings)

    assert tts.speaker_for("ta") == settings.sarvam_tts_speaker
    assert tts.language_code_for("ta") == settings.sarvam_tts_language
    assert tts.pace_for("ta") == settings.sarvam_tts_pace


def test_the_duplicate_pace_rule_is_gone():
    """`Settings.sarvam_pace_for` was a second copy of the Indic pace rule."""
    assert not hasattr(Settings, "sarvam_pace_for")
    assert "sarvam_pace_for" not in (APP_ROOT / "settings.py").read_text(encoding="utf-8")


def test_deepgram_speed_comes_from_the_catalog():
    settings = _settings()
    assert voice_catalog.deepgram_speed_for("en", settings) == 1.2
    assert voice_catalog.deepgram_speed_for("hinglish", settings) == 1.2
    assert voice_catalog.deepgram_speed_for("hi", settings) == 1.0
    assert voice_catalog.deepgram_speed_for("mr", settings) == 1.0
    # Flux accepts 0.5-1.5 in 0.05 steps.
    assert voice_catalog.deepgram_speed_for("en", _settings(deepgram_tts_speed=2.0)) == 1.5
    assert voice_catalog.deepgram_speed_for("en", _settings(deepgram_tts_speed=0.1)) == 0.5


def test_the_duplicate_deepgram_pace_rule_is_gone():
    assert not hasattr(Settings, "deepgram_speed_for")
    assert "deepgram_speed_for" not in (APP_ROOT / "settings.py").read_text(encoding="utf-8")


def test_the_live_router_does_not_index_a_tts_map_directly():
    """Direct indexing bypasses the catalog's fallback and its one identity."""
    source = (APP_ROOT / "routers" / "live_tutor_ws.py").read_text(encoding="utf-8")
    indexed = re.compile(r"\bTTS_(?:VOICES|LANGUAGES)\s*\[")
    assert not indexed.search(source)
