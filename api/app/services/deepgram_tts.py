"""Deepgram Flux TTS for the reading page.

The recitation uses Sarvam's server voice. The read-only surface has no
session, so it needs a small one-shot request: send text, get audio. Flux TTS
ships Indian English voices (Priya, Meena, Naveen), which keeps the tutor
sounding like the same person without relying on the browser's voices.
"""

from __future__ import annotations

import httpx

from ..config import Settings

DEEPGRAM_SPEAK_URL = "https://api.deepgram.com/v2/speak"

# English is the reading page's language. The other keys are here so a future
# Hindi or Marathi read-back does not have to guess a voice.
VOICE_BY_LANGUAGE = {
    "en": "flux-priya-en",
    "hinglish": "flux-priya-en",
    "hi": "flux-anjali-hi",
    "mr": "flux-pooja-mr",
}

MAX_TTS_CHARS = 2400


class DeepgramTTSError(RuntimeError):
    pass


class DeepgramTTS:
    def __init__(self, settings: Settings) -> None:
        if not settings.deepgram_api_key:
            raise DeepgramTTSError("DEEPGRAM_API_KEY is not configured.")
        self.settings = settings

    def model_for(self, language: str) -> str:
        configured = (self.settings.deepgram_tts_model or "").strip()
        if language in {"en", "hinglish"} and configured:
            return configured
        return VOICE_BY_LANGUAGE.get(language, VOICE_BY_LANGUAGE["en"])

    def speed(self, language: str = "en") -> float:
        # Flux accepts 0.5-1.5 in 0.05 steps. Hindi/Marathi read at natural
        # speed; English keeps the faster classroom pace.
        if hasattr(self.settings, "deepgram_speed_for"):
            raw = self.settings.deepgram_speed_for(language)
        elif language in {"hi", "mr"}:
            raw = getattr(self.settings, "deepgram_tts_speed_indic", 1.0)
        else:
            raw = self.settings.deepgram_tts_speed
        raw = raw or 1.0
        return round(round(min(1.5, max(0.5, raw)) / 0.05) * 0.05, 2)

    def _params(self, language: str) -> dict[str, str]:
        # Leave the encoding unspecified: the default is already mp3, while an
        # explicit encoding=mp3 goes through a slow transcode.
        return {
            "model": self.model_for(language),
            "speed": f"{self.speed(language):.2f}",
        }

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Token {self.settings.deepgram_api_key}",
            "Content-Type": "application/json",
        }

    async def synthesize(self, text: str, language: str = "en") -> tuple[bytes, str]:
        text = (text or "").strip()
        if not text:
            return b"", "audio/mpeg"
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                DEEPGRAM_SPEAK_URL,
                params=self._params(language),
                headers=self._headers(),
                json={"text": text[:MAX_TTS_CHARS]},
            )
        if response.status_code >= 400:
            raise DeepgramTTSError(
                f"Deepgram TTS failed ({response.status_code}): {response.text[:300]}"
            )
        if not response.content:
            raise DeepgramTTSError("Deepgram TTS returned no audio.")
        return response.content, response.headers.get("content-type", "audio/mpeg")

    async def stream(self, text: str, language: str = "en"):
        """Yield audio as Deepgram produces it.

        The full clip takes ~7-10 s to render but the first bytes arrive in
        ~1.5 s. Buffering the response makes the button feel broken; proxying
        the stream lets <audio> start on the first chunk.
        """
        text = (text or "").strip()
        if not text:
            return
        async with httpx.AsyncClient(timeout=30.0) as client:
            async with client.stream(
                "POST",
                DEEPGRAM_SPEAK_URL,
                params=self._params(language),
                headers=self._headers(),
                json={"text": text[:MAX_TTS_CHARS]},
            ) as response:
                if response.status_code >= 400:
                    body = await response.aread()
                    raise DeepgramTTSError(
                        f"Deepgram TTS failed ({response.status_code}): "
                        f"{body.decode('utf-8', 'replace')[:300]}"
                    )
                async for chunk in response.aiter_bytes():
                    if chunk:
                        yield chunk
