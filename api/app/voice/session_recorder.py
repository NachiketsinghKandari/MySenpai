"""Tee session audio to WAV spool files and upload them to storage.

Two kinds of recording exist:

* ``SessionAudioRecorder`` — one continuous track for the whole WebSocket run
  (``mic`` and ``assistant``). It is the durable backup of the conversation.
* ``QuestionAudioMixer`` — one **mixed** WAV per question, containing the
  child and the tutor on the same timeline. This is the recording a teacher or
  student listens back to: question 3 is a separate file from question 4, and
  the tutor is audible next to the child. ``MicMixTap`` and ``TTSMixTap`` feed
  it from the two places the streams exist in the pipeline.

Files are written to disk while the session runs; they are never accumulated
in memory as a whole session. Upload happens when a segment closes (question
boundary, or pipeline stop). A failed upload is kept in ``pending/`` and
retried on the next startup. The metadata row is reserved before the object is
written, and the spool is deleted only after the row reaches ``stored``, so a
crash leaves a retryable pair instead of an orphaned object or a missing file.
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
import wave
from array import array
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

from pipecat.frames.frames import (
    CancelFrame,
    EndFrame,
    InputAudioRawFrame,
    InterruptionFrame,
    TTSAudioRawFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from ..database_models import new_id
from ..platform.object_storage import ObjectStorage, audio_key

logger = logging.getLogger(__name__)

MIX_SAMPLE_RATE = 16000


@dataclass
class RecordedAudio:
    recording_id: str
    session_id: str
    object_key: str
    storage_backend: str
    byte_size: int
    duration_ms: int
    sample_rate: int
    status: str  # uploading | stored | pending | failed
    track: str = "mic"
    question_id: str | None = None
    question_number: int | None = None


async def _upload_recording(
    *,
    storage: ObjectStorage,
    path: Path,
    result: RecordedAudio,
    upload_timeout_s: float,
    pending_dir: Path,
    on_status: Callable[[RecordedAudio], Awaitable[None]] | None,
    label: str,
) -> Path:
    """Persist the row, upload, persist the final status, then delete the spool.

    The row must exist before the object so a crash cannot leave bytes with no
    metadata. The spool must survive until the final row update so a database
    blip is retried by the startup recovery job instead of losing the file.
    """
    if on_status is not None:
        try:
            result.status = "uploading"
            await on_status(result)
        except Exception:
            logger.exception(
                "Could not reserve %s metadata for %s", label, result.object_key
            )
            result.status = "pending"
            return _move_to_pending(path, pending_dir)

    try:
        await asyncio.wait_for(
            storage.put_file(result.object_key, path),
            timeout=upload_timeout_s,
        )
        result.status = "stored"
    except Exception:
        logger.exception(
            "%s upload failed for %s; keeping it in pending/",
            label.capitalize(),
            result.object_key,
        )
        result.status = "pending"
        return _move_to_pending(path, pending_dir)

    if on_status is not None:
        try:
            await on_status(result)
        except Exception:
            logger.exception(
                "Could not persist %s metadata for %s", label, result.object_key
            )
            result.status = "pending"
            return _move_to_pending(path, pending_dir)

    path.unlink(missing_ok=True)
    logger.info(
        "Stored %s %s (%s, %.1fs)",
        label,
        result.object_key,
        result.storage_backend,
        result.duration_ms / 1000,
    )
    return path


def _move_to_pending(path: Path, pending_dir: Path) -> Path:
    try:
        pending_dir.mkdir(parents=True, exist_ok=True)
        target = pending_dir / path.name
        path.replace(target)
        return target
    except Exception:
        logger.exception("Could not move %s to pending/", path)
        return path


class _BaseRecorder(FrameProcessor):
    def _spool_name(self, recording_id: str, *parts: str) -> str:
        suffix = "".join(f"__{part}" for part in parts if part)
        return f"{self.session_id}__{recording_id}{suffix}.wav"


class SessionAudioRecorder(_BaseRecorder):
    """Write every inbound microphone (or TTS) frame to one WAV segment."""

    def __init__(
        self,
        *,
        session_id: str,
        storage: ObjectStorage,
        spool_dir: str | Path,
        upload_timeout_s: float = 20.0,
        track: str = "mic",
        on_status: Callable[[RecordedAudio], Awaitable[None]] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.session_id = session_id
        self.storage = storage
        self.track = track if track in {"mic", "assistant"} else "mic"
        self.recording_id = new_id("aud")
        self.object_key = audio_key(session_id, self.recording_id, track=self.track)
        self.spool_dir = Path(spool_dir)
        self.pending_dir = self.spool_dir.parent / "pending"
        self.upload_timeout_s = upload_timeout_s
        self.on_status = on_status

        self.spool_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.spool_dir / self._spool_name(self.recording_id, self.track)

        self._wav: wave.Wave_write | None = None
        self._sample_rate = 16000
        self._frames = 0
        self._closed = False
        self._finalized = False
        self._lock = asyncio.Lock()

    # -- frame handling ---------------------------------------------------

    async def process_frame(self, frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)

        if isinstance(frame, InputAudioRawFrame) and self.track == "mic":
            self._write(frame.audio, frame.sample_rate)
        elif isinstance(frame, TTSAudioRawFrame) and self.track == "assistant":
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
                track=self.track,
            )

            self.path = await _upload_recording(
                storage=self.storage,
                path=self.path,
                result=result,
                upload_timeout_s=self.upload_timeout_s,
                pending_dir=self.pending_dir,
                on_status=self.on_status,
                label="session audio",
            )
            return result


@dataclass
class _MixSegment:
    recording_id: str
    question_id: str
    question_number: int
    started_at: float
    pcm: array = field(default_factory=lambda: array("h"))
    tts_pcm: array | None = None
    tts_started_at: int | None = None
    tts_rate: int = 24000
    # Where the browser will finish playing the last tutor clip, in mix
    # samples. Generation runs far ahead of playback, so the next clip of a
    # queued line must be laid down here rather than at its push time.
    tts_playback_end: int = 0


class QuestionAudioMixer:
    """Record one mixed WAV per question: child and tutor on one timeline.

    The mixer is fed from two taps because the pipeline handles the streams in
    different places: microphone frames arrive before STT, while the tutor's
    audio frames leave TTS. Feeding it from one place would either miss the
    tutor or delay the microphone behind an audio context.

    Mic frames are placed at their real arrival time. Each TTS utterance is
    placed at the moment the browser starts playing it, and a queued utterance
    goes where the previous one ends, so the tutor's voice lands where the child
    heard it instead of where the provider generated it. Generation is much
    faster than playback: a pause nudge followed by a graded reply arrives
    within a few hundred milliseconds, and laying both at their push time used
    to overlap them in the recording while live playback stayed sequential.
    """

    MAX_QUESTION_SECONDS = 900

    def __init__(
        self,
        *,
        session_id: str,
        storage: ObjectStorage,
        spool_dir: str | Path,
        upload_timeout_s: float = 20.0,
        on_status: Callable[[RecordedAudio], Awaitable[None]] | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.session_id = session_id
        self.storage = storage
        self.spool_dir = Path(spool_dir)
        self.pending_dir = self.spool_dir.parent / "pending"
        self.upload_timeout_s = upload_timeout_s
        self.on_status = on_status
        self.sample_rate = MIX_SAMPLE_RATE
        self._clock = clock or time.monotonic
        self.spool_dir.mkdir(parents=True, exist_ok=True)

        self._segment: _MixSegment | None = None
        # The segment a pending TTS clip belongs to. Pinned at ``tts_started``
        # so frames that arrive after a question boundary still land in the
        # question where the clip began.
        self._tts_segment: _MixSegment | None = None
        self._uploads: set[asyncio.Task] = set()
        self._finalized = False
        self._lock = asyncio.Lock()

    # -- question lifecycle ------------------------------------------------

    def start_question(self, question_id: str, question_number: int) -> None:
        """Close the previous question's file and begin the next one."""
        # A clip can still be in flight when the question changes. Flush what
        # has arrived into the segment where it started, then clear it so the
        # rest of that clip is never appended to a sealed (or the next) file.
        self._flush_pending_tts()
        self._seal_segment()
        self._segment = _MixSegment(
            recording_id=new_id("aud"),
            question_id=question_id,
            question_number=max(1, int(question_number)),
            started_at=self._clock(),
        )

    def _seal_segment(self) -> None:
        segment = self._segment
        self._segment = None
        if segment is None or not segment.pcm:
            return
        task = asyncio.create_task(self._finish_segment(segment))
        self._uploads.add(task)
        task.add_done_callback(self._uploads.discard)

    async def finalize(self) -> None:
        async with self._lock:
            if self._finalized:
                return
            self._finalized = True
            self._flush_pending_tts()
            self._seal_segment()
            while self._uploads:
                await asyncio.gather(*list(self._uploads), return_exceptions=True)

    # -- streams -----------------------------------------------------------

    def add_mic(self, audio: bytes, sample_rate: int | None) -> None:
        segment = self._segment
        if segment is None or not audio:
            return
        samples = self._to_array(audio)
        rate = int(sample_rate or self.sample_rate)
        if rate != self.sample_rate:
            samples = _resample(samples, rate, self.sample_rate)
        self._mix(segment, self._offset(segment), samples)

    def tts_started(self) -> None:
        # A new clip beginning before the previous one stopped must not discard
        # the earlier clip.
        self._flush_pending_tts()
        segment = self._segment
        if segment is None:
            return
        segment.tts_pcm = array("h")
        segment.tts_started_at = self._offset(segment)
        self._tts_segment = segment

    def tts_audio(self, audio: bytes, sample_rate: int | None) -> None:
        segment = self._tts_segment
        if segment is None or segment.tts_pcm is None or not audio:
            return
        segment.tts_rate = int(sample_rate or segment.tts_rate or 24000)
        segment.tts_pcm.extend(self._to_array(audio))

    def tts_stopped(self) -> None:
        self._flush_pending_tts()

    def _flush_pending_tts(self) -> None:
        segment = self._tts_segment
        if segment is None:
            return
        samples = segment.tts_pcm
        started_at = segment.tts_started_at
        segment.tts_pcm = None
        segment.tts_started_at = None
        self._tts_segment = None
        if not samples:
            return
        if segment.tts_rate != self.sample_rate:
            samples = _resample(samples, segment.tts_rate, self.sample_rate)
        # Back-to-back lines are generated in a fraction of the time they take
        # to play; the browser queues them one after another. Lay this clip
        # where the previous one will actually end, or the recording stacks the
        # tutor's lines on top of each other even though live playback is
        # sequential. A clip that starts after a real pause keeps its push time.
        place_at = max(
            started_at if started_at is not None else self._offset(segment),
            segment.tts_playback_end,
        )
        self._mix(segment, place_at, samples)
        segment.tts_playback_end = place_at + len(samples)

    def interrupt(self) -> None:
        """Speech was cut before the browser could play it."""
        segment = self._tts_segment
        if segment is not None:
            segment.tts_pcm = None
            segment.tts_started_at = None
        # The browser stops the queued audio with the interruption, so the next
        # clip starts at its own push time instead of behind a cancelled one.
        if segment is not None:
            segment.tts_playback_end = 0
        self._tts_segment = None

    def _offset(self, segment: _MixSegment) -> int:
        elapsed = max(0.0, self._clock() - segment.started_at)
        return int(elapsed * self.sample_rate)

    def _mix(self, segment: _MixSegment, offset: int, samples: array) -> None:
        if not samples:
            return
        limit = self.MAX_QUESTION_SECONDS * self.sample_rate
        if offset >= limit:
            return
        samples = samples[: limit - offset]
        pcm = segment.pcm
        end = offset + len(samples)
        if end > len(pcm):
            pcm.extend(array("h", [0]) * (end - len(pcm)))
        for index, value in enumerate(samples):
            mixed = pcm[offset + index] + value
            pcm[offset + index] = 32767 if mixed > 32767 else -32768 if mixed < -32768 else mixed

    @staticmethod
    def _to_array(audio: bytes) -> array:
        if len(audio) % 2:
            audio = audio[:-1]
        result = array("h")
        result.frombytes(audio)
        if sys.byteorder != "little":
            result.byteswap()
        return result

    # -- upload ------------------------------------------------------------

    async def _finish_segment(self, segment: _MixSegment) -> None:
        recording_id = segment.recording_id
        object_key = audio_key(
            self.session_id,
            recording_id,
            track="mix",
            question_number=segment.question_number,
        )
        path = self.spool_dir / (
            f"{self.session_id}__{recording_id}__mix__q{segment.question_number:02d}.wav"
        )
        try:
            await asyncio.to_thread(_write_wav, path, segment.pcm, self.sample_rate)
        except Exception:
            logger.exception("Could not write question audio for %s", recording_id)
            return

        duration_ms = round(len(segment.pcm) / self.sample_rate * 1000)
        result = RecordedAudio(
            recording_id=recording_id,
            session_id=self.session_id,
            object_key=object_key,
            storage_backend=self.storage.backend,
            byte_size=path.stat().st_size,
            duration_ms=duration_ms,
            sample_rate=self.sample_rate,
            status="uploading",
            track="mix",
            question_id=segment.question_id,
            question_number=segment.question_number,
        )

        await _upload_recording(
            storage=self.storage,
            path=path,
            result=result,
            upload_timeout_s=self.upload_timeout_s,
            pending_dir=self.pending_dir,
            on_status=self.on_status,
            label="question audio",
        )


class MicMixTap(FrameProcessor):
    """Feed microphone frames to the per-question mixer before STT."""

    def __init__(self, mixer: QuestionAudioMixer, **kwargs) -> None:
        super().__init__(**kwargs)
        self.mixer = mixer

    async def process_frame(self, frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, InputAudioRawFrame):
            self.mixer.add_mic(frame.audio, frame.sample_rate)
        await self.push_frame(frame, direction)


class TTSMixTap(FrameProcessor):
    """Feed the tutor's TTS frames to the per-question mixer after TTS."""

    def __init__(self, mixer: QuestionAudioMixer, **kwargs) -> None:
        super().__init__(**kwargs)
        self.mixer = mixer

    async def process_frame(self, frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSStartedFrame):
            self.mixer.tts_started()
        elif isinstance(frame, TTSAudioRawFrame):
            self.mixer.tts_audio(frame.audio, frame.sample_rate)
        elif isinstance(frame, TTSStoppedFrame):
            self.mixer.tts_stopped()
        elif isinstance(frame, InterruptionFrame):
            self.mixer.interrupt()
        await self.push_frame(frame, direction)


def _write_wav(path: Path, pcm: array, sample_rate: int) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm.tobytes())


def _resample(samples: array, source_rate: int, target_rate: int) -> array:
    """Linear resampling for the small 24 kHz -> 16 kHz TTS step."""
    if source_rate == target_rate or not samples:
        return samples
    ratio = target_rate / source_rate
    count = max(1, int(len(samples) * ratio))
    last = len(samples) - 1
    output = array("h")
    for index in range(count):
        position = index / ratio
        left = int(position)
        fraction = position - left
        if left >= last:
            output.append(samples[last])
            continue
        start = samples[left]
        end = samples[left + 1]
        output.append(int(start + (end - start) * fraction))
    return output


__all__ = [
    "MicMixTap",
    "QuestionAudioMixer",
    "RecordedAudio",
    "SessionAudioRecorder",
    "TTSMixTap",
]
