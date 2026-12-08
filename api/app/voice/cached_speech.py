"""Play stored speech instead of synthesizing it again.

This is a mixin for the live TTS service, not a processor in front of it:
Pipecat's `TTSService` queues any `TTSAudioRawFrame` that arrives from upstream
into its own audio-context manager, where nothing would play it. By intercepting
`TTSSpeakFrame` inside the service and emitting the stored clip directly to the
next processor, the cache is invisible to the rest of the pipeline.

A line that was never compiled falls through to the normal Sarvam synthesis, so
names, numbers and runtime coaching lines keep working.

Playback is paced in real time: the sink and the recorder derive the clip
length from the frames they receive, and a barge-in has to be able to stop
mid-sentence.
"""

from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict

from pipecat.frames.frames import (
    CancelFrame,
    EndFrame,
    Frame,
    InterruptionFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from app.settings import Settings
from app.core.session_cost import SessionLedger
from app.platform.object_storage import ObjectStorage, get_object_storage
from .speech_assets import TTSClip, lookup_clip

logger = logging.getLogger(__name__)

CHUNK_MS = 20
# The L1 cache is bounded by memory, not by line count: one long answer must
# not be able to flush a session's worth of short prompts. Both limits are
# module constants so a small container can lower them without a settings
# surface.
CACHE_MAX_BYTES = 64 * 1024 * 1024
CACHE_MAX_ITEMS = 128


class CachedSpeechMixin:
    """Intercept `TTSSpeakFrame` and speak from storage when the line exists."""

    def __init__(
        self,
        *,
        app_settings: Settings,
        language: str,
        ledger: SessionLedger | None = None,
        storage: ObjectStorage | None = None,
        enabled: bool = True,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._app_settings = app_settings
        self._language = language
        self._ledger = ledger
        self._storage = storage or get_object_storage()
        self._enabled = enabled
        self._cache: OrderedDict[str, TTSClip] = OrderedDict()
        self._cache_bytes = 0
        self._queue: asyncio.Queue[TTSClip] = asyncio.Queue()
        self._worker: asyncio.Task | None = None
        self._playing = False
        self._interrupted = False

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        if isinstance(frame, TTSSpeakFrame):
            clip = await self._clip_for(frame.text) if self._enabled else None
            if clip is not None:
                self._count(frame.text, cached=True)
                if self._worker is None:
                    self._worker = asyncio.create_task(self._drain())
                self._queue.put_nowait(clip)
                return
            self._count(frame.text, cached=False)
        elif isinstance(frame, InterruptionFrame):
            self._interrupted = True
            self._playing = False
            self._drain_queue()
        elif isinstance(frame, (EndFrame, CancelFrame)):
            await self._shutdown()

        await super().process_frame(frame, direction)

    def _count(self, text: str, *, cached: bool) -> None:
        if self._ledger is not None:
            self._ledger.count_speech(text, cached=cached)

    async def _clip_for(self, text: str) -> TTSClip | None:
        key = (text or "").strip()
        if not key:
            return None
        cached = self._cache.get(key)
        if cached is not None:
            self._cache.move_to_end(key)
            return cached
        clip = await lookup_clip(key, self._language, self._app_settings, self._storage)
        if clip is None:
            return None
        # One clip larger than the whole budget is still spoken, but storing it
        # would evict every short prompt and then immediately empty the cache
        # again. Return it directly.
        if clip.byte_size > CACHE_MAX_BYTES:
            return clip
        self._cache[key] = clip
        self._cache_bytes += clip.byte_size
        while self._cache_bytes > CACHE_MAX_BYTES or len(self._cache) > CACHE_MAX_ITEMS:
            evicted_key, evicted = self._cache.popitem(last=False)
            self._cache_bytes -= evicted.byte_size
            logger.debug(
                "tts_cache_evicted evicted=%s items=%s bytes=%s",
                evicted_key,
                len(self._cache),
                self._cache_bytes,
                extra={
                    "evicted": evicted_key,
                    "items": len(self._cache),
                    "bytes": self._cache_bytes,
                },
            )
        return clip

    async def prefetch(self, text: str) -> None:
        """Load a line into the clip cache before the tutor needs to say it.

        The answer is known when the question is asked. Fetching it then means
        the reveal is a cache hit instead of a database read, object fetch and
        WAV decode in front of the child's first word.
        """
        if not self._enabled:
            return
        try:
            await self._clip_for(text)
        except Exception:
            logger.debug(
                "TTS prefetch failed for %r", (text or "")[:60], exc_info=True
            )

    async def clip_for(self, text: str) -> TTSClip | None:
        """Return the cached/stored clip for a line, or None.

        The tutor uses this for the reveal payload. It is the same lookup the
        prefetch already warmed, so the marks cost no extra storage read.
        """
        if not self._enabled:
            return None
        try:
            return await self._clip_for(text)
        except Exception:
            logger.debug(
                "TTS clip lookup failed for %r", (text or "")[:60], exc_info=True
            )
            return None

    async def play_clip(self, clip: TTSClip, *, text: str = "") -> bool:
        """Play a stored clip directly, without synthesizing or looking it up.

        Used for a slice of the preloaded answer: the samples are already in
        memory, so the overlap costs no provider call and no storage read.
        Returns False when caching is off, so the caller can fall back to
        speaking the line normally.
        """
        if not self._enabled:
            return False
        self._count(text or clip.text, cached=True)
        if self._worker is None:
            self._worker = asyncio.create_task(self._drain())
        self._queue.put_nowait(clip)
        return True

    def _drain_queue(self) -> None:
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except asyncio.QueueEmpty:
                break

    async def _emit(self, frame: Frame) -> None:
        # Deliberately the base method: `TTSService.push_frame` expects an audio
        # context that this clip does not have.
        await FrameProcessor.push_frame(self, frame, FrameDirection.DOWNSTREAM)

    async def _drain(self) -> None:
        try:
            while True:
                clip = await self._queue.get()
                try:
                    self._interrupted = False
                    await self._play(clip)
                finally:
                    self._queue.task_done()
        except asyncio.CancelledError:
            return

    async def _play(self, clip: TTSClip) -> None:
        self._playing = True
        loop = asyncio.get_running_loop()
        started_at = loop.time()
        samples_per_chunk = max(1, int(clip.sample_rate * CHUNK_MS / 1000))
        await self._emit(TTSStartedFrame())
        try:
            for offset in range(0, len(clip.pcm), samples_per_chunk):
                if self._interrupted or not self._playing:
                    return
                chunk = clip.pcm[offset : offset + samples_per_chunk]
                await self._emit(
                    TTSAudioRawFrame(
                        audio=chunk.tobytes(),
                        sample_rate=clip.sample_rate,
                        num_channels=1,
                    )
                )
                played = (offset + len(chunk)) / max(1, clip.sample_rate)
                delay = started_at + played - loop.time()
                if delay > 0:
                    await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        finally:
            self._playing = False
            if not self._interrupted:
                await self._emit(TTSStoppedFrame())

    async def _shutdown(self) -> None:
        self._interrupted = True
        self._playing = False
        self._drain_queue()
        if self._worker is not None:
            self._worker.cancel()
            try:
                await self._worker
            except asyncio.CancelledError:
                pass
            self._worker = None
        self._cache.clear()
        self._cache_bytes = 0
