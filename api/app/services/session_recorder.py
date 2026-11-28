"""Tee session microphone audio to a WAV spool file and upload it to storage.

The file is written to disk while the session runs; it is never accumulated in
memory. Upload happens when the pipeline stops and is awaited by the router so
the object is durable before the WebSocket handler returns. A failed upload is
kept in ``pending/`` and retried on the next startup.
"""

from __future__ import annotations

import asyncio
import logging
import wave
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from pipecat.frames.frames import (
    CancelFrame,
    EndFrame,
    InputAudioRawFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from ..models import new_id
from .object_storage import ObjectStorage, audio_key

logger = logging.getLogger(__name__)


@dataclass
class RecordedAudio:
    recording_id: str
    session_id: str
    object_key: str
    storage_backend: str
    byte_size: int
    duration_ms: int
    sample_rate: int
    status: str  # stored | pending | failed


class SessionAudioRecorder(FrameProcessor):
    """Write every inbound microphone frame to one WAV segment."""

    def __init__(
        self,
        *,
        session_id: str,
        storage: ObjectStorage,
        spool_dir: str | Path,
        upload_timeout_s: float = 20.0,
        on_complete: Callable[[RecordedAudio], Awaitable[None]] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.session_id = session_id
        self.storage = storage
        self.recording_id = new_id("aud")
        self.object_key = audio_key(session_id, self.recording_id)
        self.spool_dir = Path(spool_dir)
        self.pending_dir = self.spool_dir.parent / "pending"
        self.upload_timeout_s = upload_timeout_s
        self.on_complete = on_complete

        self.spool_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.spool_dir / f"{session_id}__{self.recording_id}.wav"

        self._wav: wave.Wave_write | None = None
        self._sample_rate = 16000
        self._frames = 0
        self._closed = False
        self._finalized = False
        self._lock = asyncio.Lock()

    # -- frame handling ---------------------------------------------------

    async def process_frame(self, frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)

        if isinstance(frame, InputAudioRawFrame):
            self._write(frame.audio, frame.sample_rate)

        if isinstance(frame, (EndFrame, CancelFrame)):
            self.close()

        await self.push_frame(frame, direction)

    def _write(self, audio: bytes, sample_rate: int | None) -> None:
        if not audio or self._closed:
            return
        try:
            if self._wav is None:
                self._sample_rate = int(sample_rate or self._sample_rate or 16000)
                self._wav = wave.open(str(self.path), "wb")
                self._wav.setnchannels(1)
                self._wav.setsampwidth(2)
                self._wav.setframerate(self._sample_rate)
            if len(audio) % 2:
                audio = audio[:-1]
            self._wav.writeframes(audio)
            self._frames += len(audio) // 2
        except Exception:
            # A recorder failure must never take down the voice loop.
            logger.exception("Could not write session audio for %s", self.session_id)
            self._closed = True

    def close(self) -> None:
        if self._wav is not None:
            try:
                self._wav.close()
            except Exception:
                logger.exception("Could not close session audio for %s", self.session_id)
            finally:
                self._wav = None
        self._closed = True

    # -- upload -----------------------------------------------------------

    async def finalize(self) -> RecordedAudio | None:
        async with self._lock:
            if self._finalized:
                return None
            self._finalized = True
            self.close()

            if not self.path.exists() or self._frames == 0:
                self.path.unlink(missing_ok=True)
                return None

            # Include the 44-byte WAV header in the stored size.
            file_size = self.path.stat().st_size
            result = RecordedAudio(
                recording_id=self.recording_id,
                session_id=self.session_id,
                object_key=self.object_key,
                storage_backend=self.storage.backend,
                byte_size=file_size,
                duration_ms=round(self._frames / self._sample_rate * 1000),
                sample_rate=self._sample_rate,
                status="uploading",
            )

            try:
                await asyncio.wait_for(
                    self.storage.put_file(self.object_key, self.path),
                    timeout=self.upload_timeout_s,
                )
                result.status = "stored"
                self.path.unlink(missing_ok=True)
                logger.info(
                    "Stored session audio %s (%s, %.1fs)",
                    self.object_key,
                    self.storage.backend,
                    result.duration_ms / 1000,
                )
            except Exception:
                logger.exception(
                    "Audio upload failed for %s; keeping it in pending/", self.object_key
                )
                result.status = "pending"
                self._move_to_pending()

            if self.on_complete:
                try:
                    await self.on_complete(result)
                except Exception:
                    logger.exception("Could not persist audio metadata for %s", self.object_key)

            return result

    def _move_to_pending(self) -> None:
        try:
            self.pending_dir.mkdir(parents=True, exist_ok=True)
            target = self.pending_dir / self.path.name
            self.path.replace(target)
            self.path = target
        except Exception:
            logger.exception("Could not move %s to pending/", self.path)


__all__ = ["RecordedAudio", "SessionAudioRecorder"]
