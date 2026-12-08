"""Audio retention and recovery jobs.

Three jobs run at startup:
1. move abandoned spool files from a crashed process into ``pending/``
2. retry uploads that failed when a session ended
3. purge recordings past their retention date

The database row is the source of truth for what exists in object storage.
"""

from __future__ import annotations

import asyncio
import logging
import wave
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from app.settings import get_settings
from app.database import SessionLocal
from app.database_models import SessionAudio
from app.platform.object_storage import audio_key, get_object_storage
from .session_recorder import RecordedAudio

logger = logging.getLogger(__name__)


def _split_name(path: Path) -> tuple[str, str, str, int | None] | None:
    """Parse ``session__recording__track[__qNN].wav``.

    Older spool files used ``session__recording`` with the track in the
    recording id; that form is still accepted and treated as a mic track.
    """
    parts = path.stem.split("__")
    if len(parts) < 2 or not parts[0] or not parts[1]:
        return None
    session_id, recording_id = parts[0], parts[1]
    track = "mic"
    question_number: int | None = None
    for part in parts[2:]:
        if part in {"mic", "assistant", "mix"}:
            track = part
        elif part.startswith("q") and part[1:].isdigit():
            question_number = int(part[1:])
    return session_id, recording_id, track, question_number


def _wav_info(path: Path) -> tuple[int, int]:
    """Return (duration_ms, sample_rate) for a spool file."""
    try:
        with wave.open(str(path), "rb") as handle:
            frames = handle.getnframes()
            rate = handle.getframerate() or 16000
            return round(frames / rate * 1000), rate
    except Exception:
        return 0, 16000


def persist_recorded_audio(result: RecordedAudio) -> None:
    """Insert or update the metadata row for one recording segment."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        row = db.get(SessionAudio, result.recording_id)
        if row is None:
            row = SessionAudio(
                id=result.recording_id,
                session_id=result.session_id,
                object_key=result.object_key,
                expires_at=now + timedelta(days=settings.audio_retention_days),
            )
            db.add(row)
        row.storage_backend = result.storage_backend
        row.byte_size = result.byte_size
        row.duration_ms = result.duration_ms
        row.sample_rate = result.sample_rate
        row.status = result.status
        row.track = result.track
        row.question_id = result.question_id
        row.question_number = result.question_number
        db.commit()


async def save_recorded_audio(result: RecordedAudio) -> None:
    await asyncio.to_thread(persist_recorded_audio, result)


async def _ensure_row(
    session_id: str,
    recording_id: str,
    path: Path,
    *,
    track: str = "mic",
    question_number: int | None = None,
) -> SessionAudio | None:
    duration_ms, sample_rate = await asyncio.to_thread(_wav_info, path)
    settings = get_settings()
    object_key = audio_key(
        session_id,
        recording_id,
        track=track,
        question_number=question_number,
    )

    def _write() -> SessionAudio | None:
        with SessionLocal() as db:
            row = db.get(SessionAudio, recording_id)
            if row is None:
                row = SessionAudio(
                    id=recording_id,
                    session_id=session_id,
                    object_key=object_key,
                    storage_backend=get_object_storage().backend,
                    byte_size=path.stat().st_size,
                    duration_ms=duration_ms,
                    sample_rate=sample_rate,
                    status="pending",
                    track=track,
                    question_number=question_number,
                    expires_at=datetime.now(timezone.utc)
                    + timedelta(days=settings.audio_retention_days),
                )
                db.add(row)
            else:
                row.byte_size = path.stat().st_size
                row.duration_ms = duration_ms or row.duration_ms
                row.sample_rate = sample_rate or row.sample_rate
                row.track = track or row.track
                row.question_number = question_number or row.question_number
                row.status = "pending"
            db.commit()
            db.refresh(row)
            return row

    return await asyncio.to_thread(_write)


async def retry_pending_uploads() -> int:
    settings = get_settings()
    storage = get_object_storage()
    if not storage.enabled:
        return 0

    pending_dir = Path(settings.storage_local_dir) / "pending"
    if not pending_dir.is_dir():
        return 0

    uploaded = 0
    for path in sorted(pending_dir.glob("*.wav")):
        parts = _split_name(path)
        if not parts:
            continue
        session_id, recording_id, track, question_number = parts
        row = await _ensure_row(
            session_id,
            recording_id,
            path,
            track=track,
            question_number=question_number,
        )
        if row is None:
            continue
        try:
            await storage.put_file(row.object_key, path)
        except Exception:
            logger.exception("Pending audio upload still failing: %s", row.object_key)
            continue

        def _mark_stored(recording_id: str, source: Path = path) -> None:
            with SessionLocal() as db:
                current = db.get(SessionAudio, recording_id)
                if current:
                    current.status = "stored"
                    current.byte_size = source.stat().st_size
                    db.commit()

        await asyncio.to_thread(_mark_stored, recording_id)
        path.unlink(missing_ok=True)
        uploaded += 1

    if uploaded:
        logger.info("Recovered %s pending audio upload(s)", uploaded)
    return uploaded


async def cleanup_stale_spool(max_age_hours: int = 24) -> int:
    """Move recordings left behind by a crash into pending/."""
    settings = get_settings()
    spool_dir = Path(settings.storage_local_dir) / "spool"
    pending_dir = Path(settings.storage_local_dir) / "pending"
    if not spool_dir.is_dir():
        return 0

    cutoff = datetime.now().timestamp() - max_age_hours * 3600
    moved = 0
    pending_dir.mkdir(parents=True, exist_ok=True)
    for path in spool_dir.glob("*.wav"):
        if path.stat().st_mtime > cutoff:
            continue
        parts = _split_name(path)
        if not parts:
            continue
        session_id, recording_id, track, question_number = parts
        await _ensure_row(
            session_id,
            recording_id,
            path,
            track=track,
            question_number=question_number,
        )
        target = pending_dir / path.name
        path.replace(target)
        moved += 1

    if moved:
        logger.info("Moved %s stale spool file(s) to pending/", moved)
    return moved


async def purge_expired_audio() -> int:
    storage = get_object_storage()
    now = datetime.now(timezone.utc)

    def _expired_ids() -> list[tuple[str, str]]:
        with SessionLocal() as db:
            rows = db.scalars(
                select(SessionAudio).where(
                    SessionAudio.expires_at.is_not(None),
                    SessionAudio.expires_at < now,
                    SessionAudio.status != "deleted",
                )
            ).all()
            return [(row.id, row.object_key) for row in rows]

    expired = await asyncio.to_thread(_expired_ids)
    removed = 0
    for recording_id, object_key in expired:
        if storage.enabled:
            try:
                await storage.delete(object_key)
            except Exception:
                logger.exception("Could not delete expired audio %s", object_key)
                continue

        def _mark_deleted(recording_id: str) -> None:
            with SessionLocal() as db:
                row = db.get(SessionAudio, recording_id)
                if row:
                    row.status = "deleted"
                    row.deleted_at = datetime.now(timezone.utc)
                    db.commit()

        await asyncio.to_thread(_mark_deleted, recording_id)
        removed += 1

    if removed:
        logger.info("Purged %s expired audio recording(s)", removed)
    return removed


async def maintain_audio_store() -> None:
    settings = get_settings()
    if not settings.audio_recording_enabled:
        return
    try:
        await cleanup_stale_spool()
        await retry_pending_uploads()
        await purge_expired_audio()
    except Exception:
        # Storage maintenance must not stop the API from starting.
        logger.exception("Audio maintenance job failed")


__all__ = [
    "cleanup_stale_spool",
    "maintain_audio_store",
    "persist_recorded_audio",
    "purge_expired_audio",
    "retry_pending_uploads",
    "save_recorded_audio",
]
