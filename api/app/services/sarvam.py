from __future__ import annotations

import asyncio
import base64
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
import websockets

from ..config import Settings
from ..voice.catalog import language_code_for as voice_catalog_language
from ..voice.catalog import pace_for as voice_catalog_pace
from ..voice.catalog import voice_for

EventHandler = Callable[[dict], Awaitable[None]]

STT_URL = "wss://api.sarvam.ai/speech-to-text-realtime/ws"
TTS_URL = "https://api.sarvam.ai/text-to-speech"

MAX_TTS_CHARS = 2400


@dataclass(frozen=True)
class TTSFormat:
    """One explicit TTS policy: live playback or compiled speech.

    Both paths share this request builder; they differ only in the format,
    timeout and retry budget a caller asks for.
    """

    codec: str
    sample_rate: int
    timeout_s: float
    retries: int = 0
    backoff_s: float = 0.0
    media_type: str = "audio/mpeg"


LIVE_TTS = TTSFormat("mp3", 22_050, 30.0, 0, 0.0, "audio/mpeg")
# The daily compiler can outpace the per-minute quota on a large bank, so the
# build path backs off instead of leaving half a chapter uncompiled.
BUILD_TTS = TTSFormat("wav", 24_000, 60.0, 3, 1.5, "audio/wav")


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
        return voice_for(language, self.settings.sarvam_tts_speaker)

    def language_code_for(self, language: str) -> str:
        return voice_catalog_language(language, self.settings.sarvam_tts_language)

    def pace_for(self, language: str) -> float:
        """Hindi/Marathi stay at natural speed; English keeps its tuned pace."""
        return voice_catalog_pace(language, self.settings)

    async def synthesize(
        self,
        text: str,
        language: str = "en",
        *,
        format: TTSFormat = LIVE_TTS,
    ) -> tuple[bytes, str]:
        text = (text or "").strip()
        if not text:
            return b"", format.media_type

        payload = {
            "text": text[:MAX_TTS_CHARS],
            "model": self.settings.sarvam_tts_model,
            "speaker": self.speaker_for(language),
            "language_code": self.language_code_for(language),
            "pace": self.pace_for(language),
            "output_audio_codec": format.codec,
            "speech_sample_rate": format.sample_rate,
            "enable_preprocessing": True,
        }
        attempts = format.retries + 1
        async with httpx.AsyncClient(timeout=format.timeout_s) as client:
            response = None
            for attempt in range(attempts):
                response = await client.post(
                    TTS_URL,
                    headers={"api-subscription-key": self.settings.sarvam_api_key or ""},
                    json=payload,
                )
                if response.status_code != 429 and response.status_code < 500:
                    break
                if attempt + 1 < attempts:
                    await asyncio.sleep(format.backoff_s * (attempt + 1))
        if response is None or response.status_code >= 400:
            raise SarvamError(
                f"Sarvam TTS failed ({response.status_code}): {response.text[:300]}"
            )
        audios = (response.json() or {}).get("audios") or []
        if not audios:
            raise SarvamError("Sarvam TTS returned no audio.")
        return base64.b64decode(audios[0]), format.media_type
