"""The reading page's one-shot read-back picks a voice for the chapter language."""

from __future__ import annotations

from types import SimpleNamespace

from app.services.deepgram_tts import DeepgramTTS
from app.services.sarvam import SarvamTTS


def _tts() -> DeepgramTTS:
    return DeepgramTTS(
        SimpleNamespace(
            deepgram_api_key="test-key",
            deepgram_tts_model="flux-priya-en",
            deepgram_tts_speed=1.2,
            deepgram_tts_speed_indic=1.0,
        )
    )


def test_readback_voice_follows_the_chapter_language():
    tts = _tts()

    assert tts.model_for("en") == "flux-priya-en"
    assert tts.model_for("hinglish") == "flux-priya-en"
    assert tts.model_for("hi") == "flux-anjali-hi"
    assert tts.model_for("mr") == "flux-pooja-mr"


def test_readback_voice_does_not_reuse_the_english_override():
    # DEEPGRAM_TTS_MODEL is the English classroom voice. A Hindi or Marathi
    # read-back must not fall back to it just because the override is set.
    tts = _tts()
    assert tts.model_for("hi") != tts.model_for("en")
    assert tts.model_for("mr") != tts.model_for("en")


def test_readback_speed_is_natural_for_hindi_and_marathi():
    tts = _tts()
    assert round(tts.speed("en"), 2) == 1.2
    assert round(tts.speed("hinglish"), 2) == 1.2
    assert tts.speed("hi") == 1.0
    assert tts.speed("mr") == 1.0


def test_live_recitation_pace_is_natural_for_hindi_and_marathi():
    tts = SarvamTTS(
        SimpleNamespace(
            sarvam_api_key="test-key",
            sarvam_tts_pace=1.2,
            sarvam_tts_pace_indic=1.0,
        )
    )
    assert tts.pace_for("en") == 1.2
    assert tts.pace_for("hinglish") == 1.2
    assert tts.pace_for("hi") == 1.0
    assert tts.pace_for("mr") == 1.0
