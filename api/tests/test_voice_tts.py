"""The reading page's one-shot read-back picks a voice for the chapter language."""

from __future__ import annotations

from types import SimpleNamespace

from app.routers.voice_readback import readback_provider
from app.providers.deepgram.readback_tts import DeepgramTTS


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


def test_sarvam_tts_reconnects_after_a_server_error(monkeypatch):
    import asyncio

    from pipecat.services.sarvam.tts import SarvamTTSService

    from app.providers.sarvam.streaming_tts import RecoveringSarvamTTSService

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

    # While a recovery is in flight, a second server error must not queue one.
    asyncio.run(service.push_error("TTS Error: another server error"))
    assert tasks == ["sarvam-tts-recover"]
    assert service._recovering is True

    # A transport error is left to Pipecat's own reconnect path.
    service._recovering = False
    tasks.clear()
    asyncio.run(service.push_error("WebSocket closed"))
    assert tasks == []


def test_recovery_disconnects_reconnects_and_resets_the_flag():
    import asyncio

    from app.providers.sarvam.streaming_tts import RecoveringSarvamTTSService

    service = RecoveringSarvamTTSService.__new__(RecoveringSarvamTTSService)
    service._recovering = False
    calls: list[str] = []

    async def fake_disconnect():
        calls.append("disconnect")

    async def fake_connect():
        calls.append("connect")

    async def fake_set_usable(value):
        calls.append(f"set_usable:{value}")

    service._disconnect = fake_disconnect
    service._connect = fake_connect
    service.set_usable = fake_set_usable
    # The flag is True when push_error schedules this coroutine; starting from
    # the real state is what makes a missing reset observable.
    service._recovering = True

    asyncio.run(service._recover_after_tts_error())

    assert calls == ["disconnect", "connect", "set_usable:True"]
    assert service._recovering is False


def test_recovery_resets_the_flag_when_the_reconnect_fails():
    import asyncio

    from app.providers.sarvam.streaming_tts import RecoveringSarvamTTSService

    service = RecoveringSarvamTTSService.__new__(RecoveringSarvamTTSService)
    service._recovering = False
    calls: list[str] = []

    async def fake_disconnect():
        calls.append("disconnect")

    async def fake_connect():
        calls.append("connect")
        raise RuntimeError("Sarvam refused the socket")

    async def fake_set_usable(value):
        calls.append(f"set_usable:{value}")

    service._disconnect = fake_disconnect
    service._connect = fake_connect
    service.set_usable = fake_set_usable
    service._recovering = True

    # A failed reconnect is logged and swallowed; the flag must still be free
    # for the next error, otherwise the session never tries again.
    asyncio.run(service._recover_after_tts_error())

    assert calls == ["disconnect", "connect"]
    assert service._recovering is False


def test_readback_uses_sarvam_for_the_chapter_language():
    with_sarvam = SimpleNamespace(sarvam_ready=True)
    without_sarvam = SimpleNamespace(sarvam_ready=False)

    assert readback_provider("hi", with_sarvam) == "sarvam"
    assert readback_provider("mr", with_sarvam) == "sarvam"
    assert readback_provider("hinglish", with_sarvam) == "sarvam"
    assert readback_provider("en", with_sarvam) == "deepgram"
    # A missing key falls back to Deepgram rather than failing the read-back.
    assert readback_provider("hi", without_sarvam) == "deepgram"
