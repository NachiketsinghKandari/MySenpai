from __future__ import annotations

import asyncio
import base64
from collections.abc import Awaitable, Callable

from sarvamai import AsyncSarvamAI, RealtimeAudioInput, RealtimeEnd
from sarvamai.speech_to_text_realtime_streaming.socket_client import (
    AsyncSpeechToTextRealtimeStreamingSocketClient,
)

from ..config import Settings

EventHandler = Callable[[dict], Awaitable[None]]


class SarvamError(RuntimeError):
    pass


def _event_to_dict(event: object) -> dict:
    if isinstance(event, dict):
        return event
    dump = getattr(event, "model_dump", None)
    if callable(dump):
        return dump()
    return {"event": "unknown", "message": str(event)}


class SarvamSTT:
    """Server-side proxy for Sarvam realtime streaming via the official SDK.

    The browser sends raw PCM (16 kHz, mono, signed 16-bit little-endian) to
    our WebSocket. The Sarvam key never leaves the server.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        language: str | None = None,
        mode: str | None = None,
    ) -> None:
        if not settings.sarvam_api_key:
            raise SarvamError("SARVAM_API_KEY is not configured.")
        self.settings = settings
        self.language = language or settings.sarvam_stt_language
        self.mode = mode or settings.sarvam_stt_mode
        self._queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=64)
        self._socket: AsyncSpeechToTextRealtimeStreamingSocketClient | None = None
        self._closed = False

    async def send_audio(self, audio: bytes) -> None:
        if self._closed:
            return
        if self._queue.full():
            # Drop the oldest frame rather than blocking the browser socket.
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        await self._queue.put(audio)

    async def end(self) -> None:
        if self._closed:
            return
        self._closed = True
        while self._queue.full():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                break
        await self._queue.put(None)

    async def run(self, on_event: EventHandler) -> None:
        client = AsyncSarvamAI(api_subscription_key=self.settings.sarvam_api_key)
        try:
            async with client.speech_to_text_realtime_streaming.connect(
                language_code=self.language,
                model=self.settings.sarvam_stt_model,
                stream_type="fast",
                mode=self.mode,
                endpointing="vad",
                encoding="linear16",
                sample_rate="16000",
                silence_duration_ms=str(1500),
                threshold="0.35",
                min_speech_duration_ms="250",
                prefix_padding_ms="200",
            ) as socket:
                self._socket = socket

                async def sender() -> None:
                    while True:
                        chunk = await self._queue.get()
                        if chunk is None:
                            await socket.send_realtime_end(RealtimeEnd())
                            return
                        await socket.send_realtime_audio_input(
                            RealtimeAudioInput(
                                audio=base64.b64encode(chunk).decode("ascii"),
                            )
                        )

                async def receiver() -> None:
                    async for event in socket:
                        payload = _event_to_dict(event)
                        await on_event(payload)
                        if payload.get("event") == "session.end":
                            return

                await asyncio.gather(sender(), receiver())
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - provider/network dependent
            if not self._closed:
                await on_event(
                    {
                        "event": "error",
                        "message": str(exc),
                        "is_fatal": True,
                    }
                )
        finally:
            self._socket = None

    async def close(self) -> None:
        await self.end()


class SarvamTTS:
    """Bulbul v4 Flash text-to-speech through the official Sarvam SDK."""

    def __init__(self, settings: Settings) -> None:
        if not settings.sarvam_api_key:
            raise SarvamError("SARVAM_API_KEY is not configured.")
        self.settings = settings
        self._client = AsyncSarvamAI(api_subscription_key=settings.sarvam_api_key)

    def speaker_for(self, language: str) -> str:
        return {
            "en": self.settings.sarvam_tts_speaker,
            "hi": "ishita_hi_edtech",
            "hinglish": "ishita_enhi_companion",
            "mr": "ishita_mr_conversational",
            "kn": "chaitra_kn_conversation",
        }.get(language, self.settings.sarvam_tts_speaker)

    def language_code_for(self, language: str) -> str:
        return {
            "en": "en-IN",
            "hi": "hi-IN",
            "hinglish": "hi-IN",
            "mr": "mr-IN",
            "kn": "kn-IN",
        }.get(language, self.settings.sarvam_tts_language)

    async def synthesize(self, text: str, language: str = "en") -> tuple[bytes, str]:
        text = (text or "").strip()
        if not text:
            return b"", "audio/mpeg"

        try:
            response = await self._client.text_to_speech.convert(
                text=text[:2400],
                model=self.settings.sarvam_tts_model,
                speaker=self.speaker_for(language),
                language_code=self.language_code_for(language),
                pace=self.settings.sarvam_tts_pace,
                output_audio_codec="mp3",
                speech_sample_rate=22050,
                enable_preprocessing=True,
            )
        except Exception as exc:
            raise SarvamError(f"Sarvam TTS failed: {exc}") from exc

        audios = response.audios or []
        if not audios:
            raise SarvamError("Sarvam TTS returned no audio.")
        return base64.b64decode(audios[0]), "audio/mpeg"
