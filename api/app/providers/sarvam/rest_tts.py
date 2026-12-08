"""Sarvam Bulbul REST text-to-speech."""

from __future__ import annotations

import asyncio
import base64
from collections.abc import AsyncIterator

import httpx

from ...settings import Settings
from ...voice.voice_catalog import language_code_for as voice_catalog_language
from ...voice.voice_catalog import pace_for as voice_catalog_pace
from ...voice.voice_catalog import voice_for
from .api import (
    BUILD_TTS,
    LIVE_TTS,
    MAX_TTS_CHARS,
    TTS_URL,
    SarvamError,
    TTSFormat,
)


class SarvamTTS:
    """Bulbul REST adapter for one-shot read-back and the compiler."""

    media_type = LIVE_TTS.media_type
    cacheable = True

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

    async def stream(self, text: str, language: str = "en") -> AsyncIterator[bytes]:
        audio, _ = await self.synthesize(text, language)
        if audio:
            yield audio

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
                    headers={
                        "api-subscription-key": self.settings.sarvam_api_key or ""
                    },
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


__all__ = ["BUILD_TTS", "LIVE_TTS", "SarvamError", "SarvamTTS", "TTSFormat"]
