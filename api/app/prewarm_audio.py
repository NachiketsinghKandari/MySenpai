"""Daily job: turn the question bank into stored speech.

Run it from cron (or a one-shot container) once a day:

    python -m app.prewarm_audio                 # every chapter
    python -m app.prewarm_audio --dry-run       # report what is missing, spend nothing
    python -m app.prewarm_audio --chapter chp-nutrition
    python -m app.prewarm_audio --prune --dry-run   # stale rows and bytes, deletes nothing
    python -m app.prewarm_audio --prune             # delete stale rows and objects

Only missing lines are synthesized, so a second run in the same day is free.
The printed ``chars`` total is the billable size of the run at
``TTS_INR_PER_1K_CHARS`` (default ₹2.00 per 1,000 characters).

``--prune`` compiles nothing, ignores ``--chapter`` and deletes only rows whose
identity (asset version, voice, model, pace or sample rate) no longer matches
the current settings. Run it with ``--dry-run`` first.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys

from sqlalchemy import select

from .settings import get_settings
from .database import SessionLocal, init_db
from .database_models import Chapter
from .tutor.language.registry import LANGUAGES
from .voice.speech_assets import ensure_asset, lookup_clip, prewarm_chapter, prune_assets

logger = logging.getLogger("mysenpai.prewarm")


async def run(chapter_ids: list[str] | None, *, dry_run: bool) -> list[dict]:
    settings = get_settings()
    if not settings.sarvam_api_key and not dry_run:
        raise SystemExit("SARVAM_API_KEY is required to compile audio.")

    with SessionLocal() as db:
        if chapter_ids:
            chapters = [db.get(Chapter, chapter_id) for chapter_id in chapter_ids]
            missing = [
                chapter_id
                for chapter_id, chapter in zip(chapter_ids, chapters)
                if chapter is None
            ]
            if missing:
                raise SystemExit(f"Unknown chapter(s): {', '.join(missing)}")
    if not chapter_ids:
        with SessionLocal() as db:
            chapter_ids = list(db.scalars(select(Chapter.id).order_by(Chapter.id)).all())

    reports = []
    for chapter_id in chapter_ids:
        report = await prewarm_chapter(chapter_id, settings, dry_run=dry_run)
        reports.append(report)
        print(json.dumps(report, ensure_ascii=False))
    tutor_report = await prewarm_tutor_lines(settings, dry_run=dry_run)
    reports.append(tutor_report)
    print(json.dumps(tutor_report, ensure_ascii=False))
    return reports


async def prewarm_tutor_lines(settings, *, dry_run: bool = False) -> dict:
    """Compile the tutor's own fixed lines (the paused-session nudge).

    Chapter prewarm covers question-bank speech; tutor copy lines are
    spoken live and only cached when a stored clip exists, so the nudge
    line is compiled here once per language voice.
    """
    from .platform.object_storage import get_object_storage

    storage = get_object_storage()
    compiled = 0
    missing: list[str] = []
    failed: list[str] = []
    chars = 0
    for code, profile in sorted(LANGUAGES.items()):
        text = (profile.copy.get("still_there") or "").strip()
        if not text:
            continue
        if await lookup_clip(text, code, settings, storage) is not None:
            continue
        missing.append(text)
        chars += len(text)
        if dry_run:
            continue
        try:
            await ensure_asset(text, code, settings, storage)
            compiled += 1
        except Exception:  # noqa: BLE001 - one language must not stop the rest
            logger.warning("Could not compile tutor line %r (%s)", text[:60], code, exc_info=True)
            failed.append(text)
    return {
        "scope": "tutor_lines",
        "compiled": compiled,
        "missing": len(missing),
        "failed": failed,
        "chars": chars,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile tutor speech for the question bank.")
    parser.add_argument(
        "--chapter",
        action="append",
        dest="chapters",
        help="Chapter id to compile. Repeatable. Default: every chapter.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report missing lines without calling the TTS provider.",
    )
    parser.add_argument(
        "--prune",
        action="store_true",
        help="Delete stale stored-speech rows and objects. Compiles nothing.",
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)

    init_db()
    if args.prune:
        summary = asyncio.run(prune_assets(get_settings(), dry_run=args.dry_run))
        print(json.dumps(summary, ensure_ascii=False))
        return 0

    reports = asyncio.run(run(args.chapters, dry_run=args.dry_run))
    total_chars = sum(report["chars"] for report in reports)
    total_failed = sum(len(report["failed"]) for report in reports)
    rate = get_settings().tts_inr_per_1k_chars
    print(
        f"compiled={sum(report['compiled'] for report in reports)} "
        f"missing={sum(report['missing'] for report in reports)} "
        f"chars={total_chars} "
        f"estimated_inr={total_chars / 1000 * rate:.2f}"
    )
    return 1 if total_failed else 0


if __name__ == "__main__":
    sys.exit(main())
