"""Sarvam realtime speech-to-text (legacy direct adapter).

The live Pipecat pipeline uses Pipecat's Sarvam service; this adapter keeps the
keyless/browser socket path independent of the Pipecat SDK pin.
"""

from __future__ import annotations

import asyncio
import base64
import json
from collections.abc import Awaitable, Callable
from urllib.parse import urlencode

import websockets

from ...settings import Settings
from ...tutor.language import profile_for
from ..contracts import SttRequest
from .config import STT_URL
from .errors import SarvamError

EventHandler = Callable[[dict], Awaitable[None]]


def build_live(request: SttRequest):
    """The Pipecat Sarvam realtime service for one session language."""
    from pipecat.services.sarvam.stt import SarvamRealtimeSTTService
    from pipecat.transcriptions.language import Language

    profile = profile_for(request.language)
    return SarvamRealtimeSTTService(
        api_key=request.settings.sarvam_api_key or "",
        endpointing="vad",
        settings=SarvamRealtimeSTTService.Settings(
            language=Language(profile.stt_sarvam),
            stream_type="fast",
            mode=profile.stt_mode,
            silence_duration_ms=request.settings.sarvam_stt_silence_ms,
            min_speech_duration_ms=request.settings.vad_min_speech_ms,
        ),
    )


class SarvamSTT:
    """Legacy direct adapter used by the original WebSocket endpoint."""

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

    @classmethod
    def for_language(cls, settings: Settings, language: str) -> "SarvamSTT":
        """Build with the registry's Sarvam code and mode for one language."""
        profile = profile_for(language)
        return cls(settings, language=profile.stt_sarvam, mode=profile.stt_mode)

    def _url(self) -> str:
        params = {
            "language_code": self.language,
            "model": self.settings.sarvam_stt_model,
            "stream_type": "fast",
            "mode": self.mode,
            "encoding": "linear16",
            "sample_rate": 16000,
            "endpointing": "vad",
            "silence_duration_ms": self.settings.sarvam_stt_silence_ms,
            "threshold": 0.35,
            "min_speech_duration_ms": self.settings.vad_min_speech_ms,
            "prefix_padding_ms": 200,
        }
        return f"{STT_URL}?{urlencode(params)}"

    async def connect(self) -> None:
        self._ws = await websockets.connect(
            self._url(),
            additional_headers={
                "api-subscription-key": self.settings.sarvam_api_key or ""
            },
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


__all__ = ["EventHandler", "SarvamSTT", "build_live"]
