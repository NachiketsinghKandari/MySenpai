"""Pipecat Sarvam TTS services used by the live voice pipeline.

The router owns routing. These classes carry the transport recovery and the
stored-audio fast path, so the live socket does not have to.
"""

from __future__ import annotations

import logging

from pipecat.services.sarvam.tts import SarvamTTSService

from ...voice.cached_speech import CachedSpeechMixin
from ...voice.voice_catalog import language_code_for, pace_for, voice_for
from ..contracts import TtsRequest

logger = logging.getLogger(__name__)


class RecoveringSarvamTTSService(SarvamTTSService):
    """Sarvam's WebSocket can reject one long answer and then stop speaking.

    The text itself is valid: the same answer succeeds over REST and on a fresh
    socket. The long-lived session is what goes bad after an interruption. On
    the first server-side TTS error, throw the socket away and reconnect so the
    next line still has a voice instead of the pipeline writing the service off
    after three silent contexts.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._recovering = False

    async def push_error(self, error_msg: str, *args, **kwargs):
        await super().push_error(error_msg, *args, **kwargs)
        if self._recovering or not error_msg.startswith("TTS Error:"):
            return
        self._recovering = True
        self.create_task(self._recover_after_tts_error(), name="sarvam-tts-recover")

    async def _recover_after_tts_error(self) -> None:
        try:
            await self._disconnect()
            await self._connect()
            await self.set_usable(True)
            logger.info("Reconnected Sarvam TTS after a server error")
        except Exception:
            logger.exception("Could not reconnect Sarvam TTS")
        finally:
            self._recovering = False


class CachedSarvamTTSService(CachedSpeechMixin, RecoveringSarvamTTSService):
    """Sarvam with a stored-audio fast path for compiled lines."""


def build_live(request: TtsRequest) -> CachedSarvamTTSService:
    """The cached Sarvam TTS service the live pipeline speaks through."""
    return CachedSarvamTTSService(
        api_key=request.settings.sarvam_api_key or "",
        sample_rate=24_000,
        settings=SarvamTTSService.Settings(
            model=request.settings.sarvam_tts_model,
            voice=voice_for(request.language, request.settings.sarvam_tts_speaker),
            language=language_code_for(
                request.language, request.settings.sarvam_tts_language
            ),
            pace=pace_for(request.language, request.settings),
            min_buffer_size=30,
            max_chunk_length=150,
            enable_preprocessing=True,
        ),
        app_settings=request.settings,
        language=request.language,
        ledger=request.ledger,
        enabled=request.settings.tts_cache_enabled,
    )
