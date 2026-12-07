"""Backfill exact word marks on already synthesized clips.

The compiler aligns new lines as it stores them. Existing databases have WAVs
whose marks came from the local envelope estimate. This job reads those WAVs
back from object storage, runs the same one-pass alignment, and updates the
``words`` column in place. It never calls the TTS provider, so there is no
second synthesis bill.

    python -m app.align_assets --dry-run
    python -m app.align_assets --language en
    python -m app.align_assets --concurrency 8
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys

from sqlalchemy import select, update

from .config import get_settings
from .db import SessionLocal, init_db
from .models import TTSAsset
from .services.alignment import ALIGNMENT_VERSION, align_wav
from .services.object_storage import get_object_storage

logger = logging.getLogger("mysenpai.align")


async def _one(
    row_id: str,
    text: str,
    language: str,
    object_key: str,
    duration_ms: int,
    *,
    settings,
    storage,
    semaphore: asyncio.Semaphore,
) -> tuple[str, list[dict] | None, str]:
    async with semaphore:
        try:
            wav = await storage.get_bytes(object_key)
            if not wav:
                return row_id, None, "missing"
            alignment = await align_wav(
                text, wav, language, settings, duration_ms
            )
            if alignment is None:
                return row_id, None, "fallback"
            return (
                row_id,
                [span.as_dict() for span in alignment.spans],
                ALIGNMENT_VERSION,
            )
        except Exception:
            logger.exception("Could not align %s", row_id)
            return row_id, None, "failed"


async def run(
    *,
    language: str | None = None,
    limit: int | None = None,
    dry_run: bool = False,
    force: bool = False,
    concurrency: int = 8,
) -> dict:
    settings = get_settings()
    if not settings.tts_alignment_enabled:
        raise SystemExit("TTS_ALIGNMENT_ENABLED is off.")
    if not settings.deepgram_api_key and not dry_run:
        raise SystemExit("DEEPGRAM_API_KEY is required to align clips.")

    with SessionLocal() as db:
        query = select(TTSAsset).where(TTSAsset.status == "ready")
        if language:
            query = query.where(TTSAsset.language == language)
        query = query.order_by(TTSAsset.created_at)
        rows = list(db.scalars(query).all())
    targets = [
        row
        for row in rows
        if force or (row.marks_source or "envelope-v1") != ALIGNMENT_VERSION
    ]
    if limit:
        targets = targets[:limit]

    total_ms = sum(int(row.duration_ms or 0) for row in targets)
    summary = {
        "rows": len(rows),
        "targets": len(targets),
        "aligned": 0,
        "fallback": 0,
        "missing": 0,
        "failed": 0,
        "audio_ms": total_ms,
        "estimated_inr": round(
            total_ms / 60_000.0 * settings.stt_inr_per_minute_deepgram, 2
        ),
    }
    if dry_run:
        print(json.dumps(summary, ensure_ascii=False))
        return summary

    storage = get_object_storage()
    semaphore = asyncio.Semaphore(max(1, concurrency))
    results = await asyncio.gather(
        *(
            _one(
                row.id,
                row.text,
                row.language,
                row.object_key,
                int(row.duration_ms or 0),
                settings=settings,
                storage=storage,
                semaphore=semaphore,
            )
            for row in targets
        )
    )

    updates = []
    for row_id, words, source in results:
        if words is None:
            summary[source] += 1
        else:
            summary["aligned"] += 1
            updates.append((row_id, words))

    if updates:
        with SessionLocal() as db:
            for row_id, words in updates:
                db.execute(
                    update(TTSAsset)
                    .where(TTSAsset.id == row_id)
                    .values(words=words, marks_source=ALIGNMENT_VERSION)
                )
            db.commit()

    print(json.dumps(summary, ensure_ascii=False))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Backfill STT word marks on stored tutor clips."
    )
    parser.add_argument("--language", help="Only this language, e.g. en or mr.")
    parser.add_argument("--limit", type=int, help="Align at most this many rows.")
    parser.add_argument(
        "--dry-run", action="store_true", help="Report targets without calling STT."
    )
    parser.add_argument(
        "--force", action="store_true", help="Re-align rows already marked as STT."
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=None,
        help="Parallel provider calls. Default: the configured value.",
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)

    init_db()
    settings = get_settings()
    summary = asyncio.run(
        run(
            language=args.language,
            limit=args.limit,
            dry_run=args.dry_run,
            force=args.force,
            concurrency=args.concurrency or settings.tts_alignment_concurrency,
        )
    )
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
