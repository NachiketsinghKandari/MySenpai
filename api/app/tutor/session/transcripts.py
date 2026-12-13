"""Session transcript artifacts.

The database keeps every turn; this module turns a session into the two files
that leave the app:

* ``transcript.json`` — everything a future report, teacher view or model
  evaluation needs, including labels, providers and landed/missing points.
* ``transcript.txt`` — the same conversation in a form a parent can read.

Both are uploaded to the same date/class/student partition as the audio, and a
``SessionArtifact`` row links them to the session.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.settings import get_settings
from app.database_models import (
    Chapter,
    LearningSession,
    Observation,
    SessionArtifact,
    SessionAudio,
    Subject,
    Turn,
    User,
)
from app.session_questions import ordered_session_questions, snapshot_chapters
from app.platform.object_storage import ObjectStorage, session_artifact_key
from app.tutor.language.registry import prompt_text
from app.time_utils import to_local

logger = logging.getLogger(__name__)

RunDb = Callable[[Callable[[], Any]], Awaitable[Any]]


def _iso(moment: datetime | None) -> str | None:
    local = to_local(moment)
    return local.isoformat() if local else None


def _duration_s(started: datetime | None, ended: datetime | None) -> float | None:
    if not started or not ended:
        return None
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    if ended.tzinfo is None:
        ended = ended.replace(tzinfo=timezone.utc)
    return max(0.0, (ended - started).total_seconds())


def _session_chapters(db: Any, session: LearningSession, questions: list) -> tuple[dict, list]:
    """(chapter, chapters) for the transcript payload and its label.

    A chapter session keeps its single chapter entry exactly as before. A
    review set lists every snapshot chapter in first-appearance order; its
    display chapter names the sole chapter when there is one, else the set.
    """
    chapters: list[dict[str, Any]] = []
    for chapter in snapshot_chapters(db, questions):
        subject = db.get(Subject, chapter.subject_id)
        chapters.append(
            {
                "id": chapter.id,
                "title": chapter.title,
                "subject_id": chapter.subject_id,
                "subject_name": subject.name if subject else "",
            }
        )
    if getattr(session, "chapter_id", None):
        main = db.get(Chapter, session.chapter_id)
    else:
        main = None
    if main is None and len(chapters) == 1:
        main = db.get(Chapter, chapters[0]["id"])
    chapter_info = {
        "id": main.id if main else None,
        "title": main.title if main else ("Spaced review" if chapters else ""),
        "subject_id": main.subject_id if main else None,
    }
    return chapter_info, chapters


def build_transcript(
    db: Any,
    session: LearningSession,
    user: User,
    *,
    stt_provider: str | None = None,
    tts_provider: str | None = None,
) -> dict[str, Any]:
    """Assemble the JSON payload. Runs on the session's DB thread."""
    questions = ordered_session_questions(db, session)
    chapter_info, chapters_info = _session_chapters(db, session, questions)
    turns = list(
        db.scalars(
            select(Turn)
            .where(Turn.session_id == session.id)
            .order_by(Turn.created_at)
        ).all()
    )
    recordings = list(
        db.scalars(select(SessionAudio).where(SessionAudio.session_id == session.id)).all()
    )
    pauses = list(
        db.scalars(
            select(Observation)
            .where(
                Observation.session_id == session.id,
                Observation.kind == "pause",
            )
            .order_by(Observation.created_at)
        ).all()
    )
    question_text = {
        question.id: prompt_text(question, session.language) for question in questions
    }

    ended = session.completed_at
    started_local = to_local(session.started_at)
    turn_rows: list[dict[str, Any]] = []
    previous_at: datetime | None = None
    for turn in turns:
        at = to_local(turn.created_at)
        pause_ms = None
        if previous_at and at:
            pause_ms = max(0, int((at - previous_at).total_seconds() * 1000))
        turn_rows.append(
            {
                "at": at.isoformat() if at else None,
                "elapsed_s": (
                    max(0, int((at - started_local).total_seconds()))
                    if at and started_local
                    else None
                ),
                # A silence the child actually took, not just the gap between
                # two tutor lines. Useful for reviewing pacing and hesitation.
                "pause_before_ms": pause_ms,
                "speaker": turn.speaker,
                "kind": turn.kind,
                "question_id": turn.question_id,
                "question": question_text.get(turn.question_id or ""),
                "text": turn.text,
            }
        )
        previous_at = at
    payload: dict[str, Any] = {
        "schema": "mysenpai.transcript/1",
        "session_id": session.id,
        "student": {
            "id": user.id,
            "name": user.name,
            "class_level": user.class_level,
            "email": user.email,
        },
        "chapter": chapter_info,
        "chapters": chapters_info,
        "kind": getattr(session, "kind", None) or "chapter",
        "classroom_id": session.classroom_id,
        "language": session.language,
        "timezone": get_settings().app_timezone,
        "status": session.status,
        "started_at": _iso(session.started_at),
        "completed_at": _iso(ended),
        "duration_s": _duration_s(session.started_at, ended),
        "xp_earned": session.xp_earned,
        "providers": {"stt": stt_provider, "tts": tts_provider},
        "summary": session.summary,
        "turns": turn_rows,
        "pauses": [
            {
                "at": _iso(row.created_at),
                "pause_ms": int(row.label.split(":", 1)[1])
                if ":" in row.label
                else None,
                "prompt": row.note,
            }
            for row in pauses
        ],
        "recordings": [
            {
                "object_key": row.object_key,
                "duration_ms": row.duration_ms,
                "sample_rate": row.sample_rate,
                "byte_size": row.byte_size,
                "status": row.status,
            }
            for row in recordings
        ],
    }
    return payload


def label_for(payload: dict[str, Any]) -> str:
    student = payload.get("student") or {}
    chapter = payload.get("chapter") or {}
    when = payload.get("started_at") or ""
    day = when[:10]
    return " · ".join(
        part
        for part in (
            student.get("class_level"),
            student.get("name"),
            day,
            chapter.get("title"),
        )
        if part
    )


def _human_pause(ms: int) -> str:
    seconds = max(0.0, ms / 1000.0)
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, rest = divmod(int(seconds), 60)
    if minutes < 60:
        return f"{minutes}m" if rest < 5 else f"{minutes}m {rest}s"
    hours, rest_min = divmod(minutes, 60)
    return f"{hours}h" if rest_min < 5 else f"{hours}h {rest_min}m"


def render_text(payload: dict[str, Any]) -> str:
    student = payload.get("student") or {}
    chapter = payload.get("chapter") or {}
    tz_name = payload.get("timezone") or get_settings().app_timezone
    tz_label = "IST" if tz_name == "Asia/Kolkata" else tz_name
    lines = [
        "MySenpai conversation",
        f"Student: {student.get('name', '')} ({student.get('class_level', '')})",
        f"Chapter: {chapter.get('title', '')}",
        f"Language: {payload.get('language', '')}",
        f"Started ({tz_label}): {payload.get('started_at', '')}",
        f"Ended ({tz_label}): {payload.get('completed_at') or '(session open)'}",
        f"XP: {payload.get('xp_earned', 0)}",
        "",
    ]
    for turn in payload.get("turns") or []:
        stamp = ""
        if turn.get("at"):
            try:
                at = datetime.fromisoformat(turn["at"])
                # Wall-clock time in the configured zone, not elapsed seconds:
                # a 54-minute break should look like one.
                stamp = f"[{at:%H:%M:%S} {tz_label}"
                pause_ms = int(turn.get("pause_before_ms") or 0)
                if pause_ms >= 1000:
                    stamp += f" · pause {_human_pause(pause_ms)}"
                stamp += "] "
            except (TypeError, ValueError):
                stamp = ""
        speaker = {
            "assistant": get_settings().tutor_name,
            "system": "System",
        }.get(turn.get("speaker"), student.get("name", "Student"))
        lines.append(f"{stamp}{speaker}: {turn.get('text', '')}")
    return "\n".join(lines).strip() + "\n"


def _record_artifacts(db: Any, rows: list[dict[str, Any]]) -> None:
    for row in rows:
        existing = db.scalar(
            select(SessionArtifact).where(SessionArtifact.object_key == row["object_key"])
        )
        if existing:
            # A session can reconnect; the transcript is rewritten with the
            # full turn list, so update the row instead of failing on the
            # unique object key.
            existing.kind = row["kind"]
            existing.label = row["label"]
            existing.content_type = row["content_type"]
            existing.storage_backend = row["storage_backend"]
            existing.byte_size = row["byte_size"]
            existing.status = row["status"]
        else:
            db.add(SessionArtifact(**row))
    db.commit()


async def save_session_transcript(
    *,
    db: Any,
    session: LearningSession,
    user: User,
    storage: ObjectStorage,
    run_db: RunDb,
    stt_provider: str | None = None,
    tts_provider: str | None = None,
) -> list[dict[str, Any]]:
    """Write and upload transcript.json + transcript.txt, then link them.

    Called at the end of the WebSocket run, so a crash later in the request
    cannot lose the conversation. The caller owns cleanup.
    """
    if not storage.enabled:
        return []
    settings = get_settings()
    payload = await run_db(
        lambda: build_transcript(
            db, session, user, stt_provider=stt_provider, tts_provider=tts_provider
        )
    )
    payload["label"] = label_for(payload)
    body_json = json.dumps(payload, ensure_ascii=False, indent=2)
    body_text = render_text(payload)

    # Partition by the session's IST start date, not the UTC upload moment:
    # a 03:30 IST session belongs to that day even though UTC is still yesterday.
    started_local = to_local(session.started_at)
    json_key = session_artifact_key(
        session.id,
        class_level=user.class_level,
        student_name=user.name,
        filename="transcript.json",
        now=started_local,
    )
    text_key = session_artifact_key(
        session.id,
        class_level=user.class_level,
        student_name=user.name,
        filename="transcript.txt",
        now=started_local,
    )

    spool = Path(settings.storage_local_dir) / "spool"
    spool.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    for key, body, content_type in (
        (json_key, body_json, "application/json"),
        (text_key, body_text, "text/plain; charset=utf-8"),
    ):
        path = spool / f"{session.id}__{Path(key).name}"
        path.write_text(body, encoding="utf-8")
        try:
            await asyncio.wait_for(
                storage.put_file(key, path, content_type),
                timeout=settings.audio_upload_timeout_s,
            )
            status = "stored"
        except Exception:
            logger.exception("Could not upload transcript artifact %s", key)
            status = "failed"
        finally:
            path.unlink(missing_ok=True)
        rows.append(
            {
                "session_id": session.id,
                "kind": "transcript",
                "label": payload["label"],
                "object_key": key,
                "content_type": content_type,
                "storage_backend": storage.backend,
                "byte_size": len(body.encode("utf-8")),
                "status": status,
            }
        )

    if any(row["status"] == "stored" for row in rows):
        await run_db(lambda: _record_artifacts(db, rows))
    logger.info(
        "Transcript saved for %s (%s): %s",
        session.id,
        payload["label"],
        [row["object_key"] for row in rows],
    )
    return rows


__all__ = [
    "build_transcript",
    "label_for",
    "render_text",
    "save_session_transcript",
]
