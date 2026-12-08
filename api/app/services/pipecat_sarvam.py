"""Pipecat Sarvam TTS services used by the live voice pipeline.

The router owns routing. These classes carry the transport recovery and the
stored-audio fast path, so the live socket does not have to.
"""

from __future__ import annotations

import logging

from pipecat.services.sarvam.tts import SarvamTTSService

from .cached_tts import CachedSpeechMixin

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
