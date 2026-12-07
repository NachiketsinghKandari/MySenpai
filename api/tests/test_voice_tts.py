"""The reading page's one-shot read-back picks a voice for the chapter language."""

from __future__ import annotations

from types import SimpleNamespace

from app.routers.voice import readback_provider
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


def test_hindi_recitation_uses_the_hindi_voice_not_the_english_one():
    tts = SarvamTTS(
        SimpleNamespace(
            sarvam_api_key="test-key",
            sarvam_tts_speaker="aparna_en_edtech",
            sarvam_tts_language="en-IN",
            sarvam_tts_pace=1.2,
            sarvam_tts_pace_indic=1.0,
        )
    )
    assert tts.speaker_for("hi") == "aparna_hi_customer"
    assert tts.language_code_for("hi") == "hi-IN"
    assert tts.speaker_for("mr") == "ishita_mr_conversational"
    assert tts.language_code_for("mr") == "mr-IN"
    assert tts.speaker_for("hinglish") == "ishita_enhi_companion"
    assert tts.language_code_for("hinglish") == "hi-IN"


def test_english_recitation_uses_the_hinglish_companion_voice():
    tts = SarvamTTS(
        SimpleNamespace(
            sarvam_api_key="test-key",
            sarvam_tts_speaker="aparna_en_edtech",
            sarvam_tts_language="en-IN",
            sarvam_tts_pace=1.2,
            sarvam_tts_pace_indic=1.0,
        )
    )
    assert tts.speaker_for("en") == "ishita_enhi_companion"
    assert tts.language_code_for("en") == "hi-IN"


def test_pipecat_recitation_maps_english_to_hinglish():
    from app.services.voice_catalog import TTS_LANGUAGES, TTS_VOICES

    assert TTS_VOICES["en"] == "ishita_enhi_companion"
    assert TTS_LANGUAGES["en"] == "hi-IN"


def test_sarvam_tts_reconnects_after_a_server_error(monkeypatch):
    import asyncio

    from pipecat.services.sarvam.tts import SarvamTTSService

    from app.services.pipecat_sarvam import RecoveringSarvamTTSService

    service = RecoveringSarvamTTSService.__new__(RecoveringSarvamTTSService)
    service._recovering = False
    pushed: list[str] = []
    tasks: list[str] = []

    async def fake_push_error(_self, error_msg, *args, **kwargs):
        pushed.append(error_msg)

    def fake_create_task(coroutine, name=None):
        tasks.append(name or "")
        coroutine.close()

    monkeypatch.setattr(SarvamTTSService, "push_error", fake_push_error)
    monkeypatch.setattr(service, "create_task", fake_create_task, raising=False)

    asyncio.run(service.push_error("TTS Error: Text must contain a character"))
    assert pushed == ["TTS Error: Text must contain a character"]
    assert tasks == ["sarvam-tts-recover"]
    assert service._recovering is True

    # A transport error is left to Pipecat's own reconnect path.
    service._recovering = False
    tasks.clear()
    asyncio.run(service.push_error("WebSocket closed"))
    assert tasks == []


def test_readback_uses_sarvam_for_the_chapter_language():
    with_sarvam = SimpleNamespace(sarvam_ready=True)
    without_sarvam = SimpleNamespace(sarvam_ready=False)

    assert readback_provider("hi", with_sarvam) == "sarvam"
    assert readback_provider("mr", with_sarvam) == "sarvam"
    assert readback_provider("hinglish", with_sarvam) == "sarvam"
    assert readback_provider("en", with_sarvam) == "deepgram"
    # A missing key falls back to Deepgram rather than failing the read-back.
    assert readback_provider("hi", without_sarvam) == "deepgram"
