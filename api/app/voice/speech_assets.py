"""Pre-synthesized tutor speech, addressed by its text.

A line of tutor speech is a pure function of ``(text, language, voice, model,
pace)``. That makes it cacheable across every chapter and every child. The
compiler in `app.prewarm_audio` fills this table once a day; the live pipeline reads
it and only falls back to Sarvam when a line has never been compiled (a name,
a number, a coaching line assembled at runtime).

Each asset also carries word spans. They are recovered from the audio at build
time, so replaying one word is a byte range on a stored file rather than a new
synthesis call.
"""

from __future__ import annotations

import array
import asyncio
import hashlib
import io
import logging
import sys
import tempfile
import threading
import wave
import weakref
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.settings import Settings
from app.database import SessionLocal
from app.database_models import TTSAsset, new_id
from ..providers.deepgram.word_alignment import align_wav
from .word_marks import (
    ALIGNMENT_VERSION,
    ENVELOPE_VERSION,
    MarksError,
    WordMark,
    WordMarks,
    normalize_text,
)
from .speech_text import pause_parts
from app.platform.object_storage import ObjectStorage, get_object_storage
from ..providers.sarvam import BUILD_TTS, SarvamError, SarvamTTS
from .voice_catalog import language_code_for, pace_for, voice_for
from .word_timing import word_spans

logger = logging.getLogger(__name__)

SAMPLE_RATE = BUILD_TTS.sample_rate
MAX_CHARS = 2400
ASSET_VERSION = "wav24-v1"


def asset_identity(text: str, language: str, settings: Settings) -> tuple[str, str, str, float]:
    """The four values that change how a line sounds."""
    voice = voice_for(language, settings.sarvam_tts_speaker)
    language_code = language_code_for(language, settings.sarvam_tts_language)
    pace = pace_for(language, settings)
    return voice, language_code, settings.sarvam_tts_model, pace


def cache_key(text: str, language: str, settings: Settings) -> str:
    voice, language_code, model, pace = asset_identity(text, language, settings)
    raw = "|".join(
        [
            ASSET_VERSION,
            normalize_text(text),
            language,
            voice,
            language_code,
            model,
            f"{pace:.2f}",
            str(SAMPLE_RATE),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]


def asset_key(cache_key_value: str) -> str:
    return f"tts/{cache_key_value[:2]}/{cache_key_value}.wav"


class _LoopLocks:
    """Per-key compile locks for one event loop."""

    __slots__ = ("locks", "waiters")

    def __init__(self) -> None:
        self.locks: dict[str, asyncio.Lock] = {}
        self.waiters: dict[str, int] = {}


# `asyncio.Lock` binds to the loop that first waits on it, so the registry is
# keyed by loop: a process (or a test runner) may serve several loops over its
# lifetime without a stale lock ever raising "attached to a different loop".
_registries: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, _LoopLocks] = (
    weakref.WeakKeyDictionary()
)
_registries_guard = threading.Lock()


def _registry() -> _LoopLocks:
    loop = asyncio.get_running_loop()
    with _registries_guard:
        registry = _registries.get(loop)
        if registry is None:
            registry = _LoopLocks()
            _registries[loop] = registry
        return registry


@asynccontextmanager
async def _asset_lock(key: str):
    """One in-flight compile per key, per process and event loop.

    The waiter count lets the last caller remove the lock, so a long-running
    process does not retain one lock object per line it has ever compiled.
    Cancellation still runs the ``finally`` and releases its slot.
    """
    registry = _registry()
    lock = registry.locks.get(key)
    if lock is None:
        lock = asyncio.Lock()
        registry.locks[key] = lock
    registry.waiters[key] = registry.waiters.get(key, 0) + 1
    try:
        async with lock:
            yield
    finally:
        remaining = registry.waiters.get(key, 1) - 1
        if remaining > 0:
            registry.waiters[key] = remaining
        else:
            registry.waiters.pop(key, None)
            registry.locks.pop(key, None)


def _decode_wav(data: bytes) -> tuple[array.array, int]:
    with wave.open(io.BytesIO(data), "rb") as handle:
        if handle.getnchannels() != 1 or handle.getsampwidth() != 2:
            raise SarvamError("TTS returned more than one channel or a non-16-bit clip.")
        rate = handle.getframerate()
        raw = handle.readframes(handle.getnframes())
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder == "big":
        samples.byteswap()
    return samples, rate


def encode_wav(samples: array.array, sample_rate: int) -> bytes:
    if sys.byteorder == "big":
        samples = array.array("h", samples)
        samples.byteswap()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(samples.tobytes())
    return buffer.getvalue()


def clip_duration_ms(samples: array.array, sample_rate: int) -> int:
    if sample_rate <= 0:
        return 0
    return round((len(samples) / sample_rate) * 1000)


@dataclass(frozen=True)
class TTSClip:
    cache_key: str
    text: str
    language: str
    sample_rate: int
    duration_ms: int
    words: WordMarks
    pcm: array.array
    marks_source: str = ENVELOPE_VERSION

    def word(self, index: int) -> WordMark | None:
        return self.words.word(index)

    @property
    def byte_size(self) -> int:
        """The size this clip adds to the live cache: 16-bit mono PCM."""
        return len(self.pcm) * 2

    def to_wav(self) -> bytes:
        """Re-encode the PCM. The live cache keeps one copy, not two."""
        return encode_wav(self.pcm, self.sample_rate)

    def slice_wav(
        self,
        start_ms: int,
        end_ms: int,
        *,
        lead_ms: int = 90,
        tail_ms: int = 120,
    ) -> bytes:
        """One word (or phrase), with a little air so it does not clip."""
        # The PCM is the authority. A legacy row may still carry a stale
        # duration, and slicing past len(pcm) would append silence or shorten
        # the file depending on the backend.
        total_ms = (len(self.pcm) / self.sample_rate) * 1000.0 if self.sample_rate > 0 else 0.0
        start = max(0, int(start_ms) - lead_ms)
        end = min(total_ms, int(end_ms) + tail_ms)
        if end <= start:
            end = min(total_ms, start + 200)
        first = int(start * self.sample_rate / 1000)
        last = min(len(self.pcm), max(first + 1, int(end * self.sample_rate / 1000)))
        return encode_wav(self.pcm[first:last], self.sample_rate)

    def slice_pcm(
        self,
        start_ms: int,
        end_ms: int,
        *,
        lead_ms: int = 0,
        tail_ms: int = 0,
    ) -> TTSClip:
        """One span of the stored PCM, ready to play without re-synthesis.

        Clamping matches `slice_wav`: the PCM is the authority, and a span that
        falls outside it is shortened rather than padded. The marks are carried
        unchanged; playback only needs the samples and the sample rate.
        """
        total_ms = (
            (len(self.pcm) / self.sample_rate) * 1000.0
            if self.sample_rate > 0
            else 0.0
        )
        start = max(0, int(start_ms) - lead_ms)
        end = min(total_ms, int(end_ms) + tail_ms)
        if end <= start:
            end = min(total_ms, start + 200)
        first = int(start * self.sample_rate / 1000)
        last = min(len(self.pcm), max(first + 1, int(end * self.sample_rate / 1000)))
        pcm = self.pcm[first:last]
        duration = (
            int(round(len(pcm) * 1000.0 / self.sample_rate))
            if self.sample_rate > 0
            else 0
        )
        return TTSClip(
            cache_key=f"{self.cache_key}#{first}-{last}",
            text=self.text,
            language=self.language,
            sample_rate=self.sample_rate,
            duration_ms=duration,
            words=self.words,
            pcm=pcm,
            marks_source=self.marks_source,
        )


def _row_to_clip(row: TTSAsset, data: bytes, *, strict: bool = False) -> TTSClip | None:
    try:
        samples, rate = _decode_wav(data)
    except Exception:  # noqa: BLE001 - a broken object must read as a miss
        logger.warning("Stored TTS asset %s is not a readable WAV", row.cache_key)
        return None
    duration = clip_duration_ms(samples, rate)
    source = getattr(row, "marks_source", ENVELOPE_VERSION) or ENVELOPE_VERSION
    try:
        marks = WordMarks.from_storage(
            row.words,
            text=row.text,
            duration_ms=duration,
            source=source,
        )
    except MarksError as exc:
        logger.warning("Stored TTS asset %s has invalid word marks: %s", row.cache_key, exc)
        if strict:
            raise
        return None
    return TTSClip(
        cache_key=row.cache_key,
        text=row.text,
        language=row.language,
        sample_rate=rate,
        duration_ms=duration,
        words=marks,
        pcm=samples,
        marks_source=marks.source,
    )


def _load_row(key: str) -> TTSAsset | None:
    with SessionLocal() as db:
        return db.scalar(
            select(TTSAsset).where(
                TTSAsset.cache_key == key,
                TTSAsset.status == "ready",
            )
        )


async def lookup_clip(
    text: str,
    language: str,
    settings: Settings,
    storage: ObjectStorage | None = None,
    *,
    strict: bool = False,
) -> TTSClip | None:
    """Return the stored clip for this exact line, or None on a miss.

    ``strict`` is for the word route: a stored row whose marks cannot be made
    canonical must read as a clear 404, not as "not compiled yet".
    """
    text = normalize_text(text)
    if not text or len(text) > MAX_CHARS:
        return None
    key = cache_key(text, language, settings)
    row = await asyncio.to_thread(_load_row, key)
    if row is None:
        return None
    storage = storage or get_object_storage()
    data = await storage.get_bytes(row.object_key)
    if not data:
        # The row and the object disagree; treat it as a miss and let the
        # compiler repair it rather than serving a broken clip.
        return None
    return _row_to_clip(row, data, strict=strict)


async def synthesize_wav(text: str, language: str, settings: Settings) -> bytes:
    """Compatibility wrapper: compile a line with the build TTS policy."""
    audio, _ = await SarvamTTS(settings).synthesize(text, language, format=BUILD_TTS)
    return audio


async def ensure_asset(
    text: str,
    language: str,
    settings: Settings,
    storage: ObjectStorage | None = None,
) -> TTSAsset:
    """Compile one line if it is missing. Idempotent and safe to re-run.

    Concurrent callers for the same line in one process share one synthesis:
    the per-key lock is rechecked against both the row and the stored object
    before any provider call. The database unique key remains the cross-process
    guard; two workers may both synthesize, and the loser keeps the winner's
    row.
    """
    text = normalize_text(text)
    if not text:
        raise ValueError("Cannot compile an empty line.")
    voice, _language_code, model, pace = asset_identity(text, language, settings)
    key = cache_key(text, language, settings)
    storage = storage or get_object_storage()
    if storage.backend == "off":
        raise SarvamError("Object storage is off; a TTS asset cannot be stored.")

    existing = await asyncio.to_thread(_load_row, key)
    if existing is not None and await storage.exists(existing.object_key):
        return existing

    async with _asset_lock(key):
        # Another caller may have compiled this line while we waited.
        existing = await asyncio.to_thread(_load_row, key)
        if existing is not None and await storage.exists(existing.object_key):
            return existing

        wav = await synthesize_wav(text, language, settings)
        samples, rate = _decode_wav(wav)
        duration = clip_duration_ms(samples, rate)
        # Recognize the finished clip once. The ordinal mapping keeps the authored
        # token even when the transcript spells it differently; if the pass fails,
        # the local envelope estimate is still good enough to ship.
        alignment = await align_wav(text, wav, language, settings, duration)
        tokens = text.split()
        if alignment is not None:
            try:
                marks = WordMarks.build(
                    tokens,
                    [span.start_ms for span in alignment.spans],
                    text=text,
                    duration_ms=duration,
                    source=ALIGNMENT_VERSION,
                    ends_ms=[span.end_ms for span in alignment.spans],
                )
            except MarksError:
                logger.info("Aligned marks rejected for %r; using the envelope.", text[:60])
                marks = None
        else:
            marks = None
        if marks is None:
            # `samples` is already a compact array('h'); converting it to a Python
            # list buys 10% in the scan and costs several megabytes per long line.
            marks = word_spans(
                tokens,
                duration,
                samples,
                rate,
                text=text,
                source=ENVELOPE_VERSION,
            )
        object_key = asset_key(key)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as handle:
            handle.write(wav)
            temp_path = Path(handle.name)
        try:
            await storage.put_file(object_key, temp_path, "audio/wav")
        finally:
            temp_path.unlink(missing_ok=True)

        values = {
            "object_key": object_key,
            "storage_backend": storage.backend,
            "media_type": "audio/wav",
            "sample_rate": rate,
            "duration_ms": duration,
            "byte_size": len(wav),
            "words": marks.as_dict(),
            "marks_source": marks.source,
            "marks_schema": 2,
            "status": "ready",
            "error": None,
        }

        if existing is not None:
            # The row survived but its object did not (a failed upload, a
            # lifecycle rule, a manual delete). Repair that row in place; a
            # duplicate insert would violate the unique key.
            with SessionLocal() as db:
                row = db.get(TTSAsset, existing.id)
                if row is None:
                    row = db.scalar(select(TTSAsset).where(TTSAsset.cache_key == key))
                if row is not None:
                    for name, value in values.items():
                        setattr(row, name, value)
                    db.commit()
                    db.refresh(row)
                    logger.info(
                        "tts_asset_repaired cache_key=%s object_key=%s",
                        key,
                        object_key,
                        extra={"cache_key": key, "object_key": object_key},
                    )
                    return row

        row = TTSAsset(
            id=new_id("tts"),
            cache_key=key,
            text=text,
            language=language,
            voice=voice,
            model=model,
            pace=pace,
            **values,
        )
        try:
            with SessionLocal() as db:
                db.add(row)
                db.commit()
                db.refresh(row)
        except IntegrityError:
            # Another worker compiled the same line first. Keep its row.
            with SessionLocal() as db:
                stored = db.scalar(select(TTSAsset).where(TTSAsset.cache_key == key))
                if stored is not None:
                    return stored
            raise
        return row


def spoken_lines(question, language: str) -> list[str]:
    """Every static line a question needs, split the way the tutor speaks it."""
    from app.tutor.pedagogy.coaching import copy_for, fixed_lines, spoken_chunk_lines
    from app.tutor.pedagogy.question_content import (
        chunk_labels,
        hint_text,
        model_answer,
        prompt_text,
    )

    lines: list[str] = []
    prompt = prompt_text(question, language)
    lines.extend(pause_parts(prompt))
    hint = hint_text(question, language)
    if hint and hint != prompt:
        lines.extend(pause_parts(hint))
    answer = getattr(question, "expected_answer", "") or ""
    if answer:
        lines.append(answer)
    # Uploaded chapters have no written answer; the reveal falls back to the
    # points joined in authored order, so compile that exact line too.
    model = model_answer(question)
    if model:
        lines.append(model)
    for label in chunk_labels(question):
        if label:
            lines.append(label)
    # Every correction is the point's own words. Cues are no longer spoken.
    lines.extend(spoken_chunk_lines(question, language))
    lines.extend(fixed_lines(language))
    follow_up = getattr(question, "follow_up", "") or ""
    if follow_up:
        lines.append(copy_for(language)["followup_intro"].format(follow_up=follow_up))
    cleaned = [normalize_text(item) for item in lines]
    return list(dict.fromkeys(line for line in cleaned if line))


async def prewarm_chapter(
    chapter_id: str,
    settings: Settings,
    storage: ObjectStorage | None = None,
    *,
    dry_run: bool = False,
) -> dict:
    """Compile every static line of one chapter and report what is missing."""
    from app.database_models import Chapter, Question

    storage = storage or get_object_storage()
    with SessionLocal() as db:
        chapter = db.get(Chapter, chapter_id)
        if chapter is None:
            raise ValueError(f"Unknown chapter: {chapter_id}")
        language = chapter.language or "en"
        questions = list(
            db.scalars(
                select(Question)
                .where(Question.chapter_id == chapter_id)
                .order_by(Question.number)
            ).all()
        )
        texts: list[str] = []
        for question in questions:
            texts.extend(spoken_lines(question, language))

    unique: list[str] = []
    seen: set[str] = set()
    for text in texts:
        key = cache_key(text, language, settings)
        if key in seen:
            continue
        seen.add(key)
        unique.append(text)

    missing: list[str] = []
    for text in unique:
        row = await asyncio.to_thread(_load_row, cache_key(text, language, settings))
        # A row whose object disappeared is still a missing line: the compile
        # path repairs it in place instead of skipping it forever.
        if row is None or not await storage.exists(row.object_key):
            missing.append(text)

    compiled = 0
    failed: list[str] = []
    if not dry_run:
        for text in missing:
            try:
                await ensure_asset(text, language, settings, storage)
                compiled += 1
            except Exception as exc:  # noqa: BLE001 - one bad line must not stop the chapter
                logger.warning("Could not compile %r: %s", text[:60], exc)
                failed.append(text)

    return {
        "chapter_id": chapter_id,
        "language": language,
        "lines": len(unique),
        "missing": len(missing),
        "compiled": compiled,
        "failed": failed,
        "chars": sum(len(text) for text in missing),
    }


async def prune_assets(
    settings: Settings,
    storage: ObjectStorage | None = None,
    *,
    dry_run: bool = True,
) -> dict:
    """Delete rows and objects whose identity no longer matches the settings.

    A row is stale when ``cache_key(row.text, row.language, settings)`` differs
    from the stored key: the asset version, voice, model, pace or sample rate
    changed, so the row can never be read again. Content orphans — rows on the
    current key whose line left the question bank — are deliberately out of
    scope for this job.

    ``dry_run`` reports the same counts and bytes without deleting anything.
    """
    storage = storage or get_object_storage()
    with SessionLocal() as db:
        rows = list(db.scalars(select(TTSAsset)).all())

    stale = [
        row
        for row in rows
        if cache_key(row.text, row.language, settings) != row.cache_key
    ]
    summary = {
        "rows": len(rows),
        "stale": len(stale),
        "deleted": 0,
        "objects": 0,
        "bytes": 0,
        "dry_run": dry_run,
    }
    if dry_run:
        # Report what an apply run would free, and touch nothing.
        summary["bytes"] = sum(int(row.byte_size or 0) for row in stale)
        return summary

    for row in stale:
        freed = int(row.byte_size or 0)
        # Claim the row before touching its object. A concurrent ensure_asset
        # may have repaired this row with a fresh object after the scan; the
        # cache_key guard leaves that row (and its new object) alone.
        with SessionLocal() as db:
            claimed = db.execute(
                delete(TTSAsset)
                .where(
                    TTSAsset.id == row.id,
                    TTSAsset.cache_key == row.cache_key,
                )
                .returning(TTSAsset.id)
            ).first()
            db.commit()
        if claimed is None:
            continue
        summary["deleted"] += 1
        summary["bytes"] += freed
        try:
            if await storage.exists(row.object_key):
                await storage.delete(row.object_key)
                summary["objects"] += 1
        except Exception:
            # The row is gone; a later sweep can remove the orphan object.
            logger.exception("Could not delete stale TTS object %s", row.object_key)
        logger.info(
            "tts_asset_pruned cache_key=%s bytes=%s",
            row.cache_key,
            freed,
            extra={"cache_key": row.cache_key, "bytes": freed},
        )
    return summary
