from __future__ import annotations

import asyncio
import base64
import json
from collections.abc import Awaitable, Callable
from urllib.parse import urlencode

import httpx
import websockets

from ..config import Settings

EventHandler = Callable[[dict], Awaitable[None]]

STT_URL = "wss://api.sarvam.ai/speech-to-text-realtime/ws"
TTS_URL = "https://api.sarvam.ai/text-to-speech"


class SarvamError(RuntimeError):
    pass


class SarvamSTT:
    """Legacy direct adapter used by the original WebSocket endpoint.

    The Pipecat endpoint uses Pipecat's Sarvam services instead. This adapter
    remains so the old voice path and its tests keep working independently of
    the Pipecat SDK pin.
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
        self._ws: websockets.WebSocketClientProtocol | None = None
        self._closed = False

    def _url(self) -> str:
        params = {
            "language_code": self.language,
            "model": self.settings.sarvam_stt_model,
            "stream_type": "fast",
            "mode": self.mode,
            "encoding": "linear16",
            "sample_rate": 16000,
            "endpointing": "vad",
            "silence_duration_ms": 1500,
            "threshold": 0.35,
            "min_speech_duration_ms": 250,
            "prefix_padding_ms": 200,
        }
        return f"{STT_URL}?{urlencode(params)}"

    async def connect(self) -> None:
        self._ws = await websockets.connect(
            self._url(),
            additional_headers={"api-subscription-key": self.settings.sarvam_api_key or ""},
            max_size=8 * 1024 * 1024,
            ping_interval=20,
            ping_timeout=20,
        )

    async def send_audio(self, audio: bytes) -> None:
        if self._closed:
            return
        if self._queue.full():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        await self._queue.put(audio)

    async def end(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self._queue.put(None)

    async def run(self, on_event: EventHandler) -> None:
        if self._ws is None:
            await self.connect()

        async def sender() -> None:
            assert self._ws is not None
            while True:
                chunk = await self._queue.get()
                if chunk is None:
                    try:
                        await self._ws.send(json.dumps({"event": "end"}))
                    except Exception:
                        pass
                    return
                await self._ws.send(
                    json.dumps(
                        {
                            "event": "audio_input",
                            "audio": base64.b64encode(chunk).decode("ascii"),
                        }
                    )
                )

        async def receiver() -> None:
            assert self._ws is not None
            try:
                async for raw in self._ws:
                    try:
                        event = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    await on_event(event)
            except websockets.ConnectionClosed:
                await on_event({"event": "closed"})
            except Exception as exc:  # pragma: no cover - provider dependent
                await on_event({"event": "error", "message": str(exc)})

        try:
            await asyncio.gather(sender(), receiver())
        finally:
            await self.close()

    async def close(self) -> None:
        self._closed = True
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None


class SarvamTTS:
    """Legacy Bulbul REST adapter for the original WebSocket endpoint."""

    def __init__(self, settings: Settings) -> None:
        if not settings.sarvam_api_key:
            raise SarvamError("SARVAM_API_KEY is not configured.")
        self.settings = settings

    def speaker_for(self, language: str) -> str:
        return {
            # English chapters read with the Hinglish companion voice; see the
            # pipecat path for why.
            "en": "ishita_enhi_companion",
            "hi": "aparna_hi_customer",
            "hinglish": "ishita_enhi_companion",
            "mr": "ishita_mr_conversational",
            "kn": "chaitra_kn_conversation",
        }.get(language, self.settings.sarvam_tts_speaker)

    def language_code_for(self, language: str) -> str:
        return {
            "en": "hi-IN",
            "hi": "hi-IN",
            "hinglish": "hi-IN",
            "mr": "mr-IN",
            "kn": "kn-IN",
        }.get(language, self.settings.sarvam_tts_language)

    def pace_for(self, language: str) -> float:
        """Hindi/Marathi stay at natural speed; English keeps its tuned pace."""
        return (
            self.settings.sarvam_tts_pace_indic
            if language in {"hi", "mr"}
            else self.settings.sarvam_tts_pace
        )

    async def synthesize(self, text: str, language: str = "en") -> tuple[bytes, str]:
        text = (text or "").strip()
        if not text:
            return b"", "audio/mpeg"

        payload = {
            "text": text[:2400],
            "model": self.settings.sarvam_tts_model,
            "speaker": self.speaker_for(language),
            "language_code": self.language_code_for(language),
            "pace": self.pace_for(language),
            "output_audio_codec": "mp3",
            "speech_sample_rate": 22050,
            "enable_preprocessing": True,
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                TTS_URL,
                headers={"api-subscription-key": self.settings.sarvam_api_key or ""},
                json=payload,
            )
        if response.status_code >= 400:
            raise SarvamError(f"Sarvam TTS failed ({response.status_code}): {response.text[:300]}")
        body = response.json()
        audios = body.get("audios") or []
        if not audios:
            raise SarvamError("Sarvam TTS returned no audio.")
        return base64.b64decode(audios[0]), "audio/mpeg"
