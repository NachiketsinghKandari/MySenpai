"""Fill missing derived fields (variants, accepts, traps, implied_by) by LLM.

    python scripts/enrich_questions.py             # dry run (default)
    python scripts/enrich_questions.py --apply     # write admitted fields
    python scripts/enrich_questions.py --all --apply --limit 20
    python scripts/enrich_questions.py --chapter-id chp-... --apply

By default only questions missing at least one storable variant for a
language other than their chapter language, or recall questions with no
traps yet, are targeted. ``--all`` targets every question. Canonical
prompt, answer and key points are never changed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import inspect, select  # noqa: E402

from app.content.enrichment import enrich_question  # noqa: E402
from app.content.language_detect import VARIANT_FIELD  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.database_models import Chapter, Question  # noqa: E402
from app.settings import get_settings  # noqa: E402

_STORABLE_VARIANTS = ("hi", "hinglish", "mr")
_COUNTERS = ("variants", "accepts", "traps", "implied_by")


def _chapter_languages(db) -> dict[str, str | None]:
    """Chapter id -> language in one select; a missing chapter maps to None."""
    try:
        bind = db.get_bind()
        if bind is None or not inspect(bind).has_table("chapters"):
            return {}
    except Exception:  # noqa: BLE001 - a table-less test engine has no map
        return {}
    return {row.id: row.language for row in db.scalars(select(Chapter)).all()}


def _needs_enrichment(row: Question, language: str | None, *, all_rows: bool) -> bool:
    if all_rows:
        return True
    chapter_language = (language or "en").strip().lower()
    for code in _STORABLE_VARIANTS:
        if code == chapter_language:
            continue
        value = getattr(row, VARIANT_FIELD[code], None)
        if not value or not str(value).strip():
            return True
    # Recall questions without traps can still gain traps/implied_by.
    if getattr(row, "kind", None) != "compare" and not getattr(row, "traps", None):
        return True
    return False


def _target_ids(db, *, chapter_id, all_rows, limit) -> list[tuple[str, str]]:
    languages = _chapter_languages(db)
    rows = list(
        db.scalars(
            select(Question).order_by(
                Question.chapter_id, Question.number, Question.id
            )
        ).all()
    )
    if chapter_id:
        rows = [row for row in rows if row.chapter_id == chapter_id]
    targets = [
        (row.id, row.chapter_id)
        for row in rows
        if _needs_enrichment(row, languages.get(row.chapter_id), all_rows=all_rows)
    ]
    return targets[:limit] if limit is not None else targets


async def run_enrichment(
    *,
    apply: bool = False,
    limit: int | None = None,
    chapter_id: str | None = None,
    all_rows: bool = False,
    session_factory=SessionLocal,
    settings=None,
) -> dict:
    """Report (and optionally write) enrichment for the targeted questions."""
    resolved = settings if settings is not None else get_settings()
    with session_factory() as db:
        targets = _target_ids(
            db, chapter_id=chapter_id, all_rows=all_rows, limit=limit
        )
    summary: dict = {
        "targets": len(targets),
        "applied": 0,
        "failed": 0,
        "admitted": {key: 0 for key in _COUNTERS},
        "rejected": {key: 0 for key in _COUNTERS},
        "est_inr": len(targets) * float(getattr(resolved, "llm_inr_per_call", 0.05)),
        "dry_run": not apply,
    }
    if not apply:
        return summary
    for question_id, chapter_pk in targets:
        try:
            with session_factory() as db:
                question = db.get(Question, question_id)
                chapter = db.get(Chapter, chapter_pk)
                if question is None or chapter is None:
                    summary["failed"] += 1
                    continue
                outcome = await enrich_question(
                    db, question, chapter, settings=resolved
                )
        except Exception:  # noqa: BLE001 - one bad row never stops the run
            summary["failed"] += 1
            continue
        for key in _COUNTERS:
            summary["admitted"][key] += int(outcome.admitted.get(key, 0))
            summary["rejected"][key] += int(outcome.rejected.get(key, 0))
        # enrich_question never raises; a skipped=="error" outcome is a failure.
        if outcome.skipped == "error":
            summary["failed"] += 1
        else:
            summary["applied"] += 1
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fill missing derived fields via the LLM."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write admitted fields (default is dry-run).",
    )
    parser.add_argument(
        "--limit", type=int, default=None, help="Cap targeted questions."
    )
    parser.add_argument("--chapter-id", default=None, help="Only this chapter.")
    parser.add_argument(
        "--all", dest="all_rows", action="store_true", help="Target every question."
    )
    args = parser.parse_args()

    init_db()
    summary = asyncio.run(
        run_enrichment(
            apply=args.apply,
            limit=args.limit,
            chapter_id=args.chapter_id,
            all_rows=args.all_rows,
        )
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
