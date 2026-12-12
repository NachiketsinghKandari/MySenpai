"""Backfill the required-word bag on questions that do not have one yet.

The gap opened when ``questions.required_words`` landed: older rows hold
NULL. This job derives the bag from each row's own answer and key points
(the same derivation the runtime fallback uses, no model call) and writes
it back. Comparison questions stay NULL, matching how ingestion stores
them. Rows that already carry a bag are never touched in fill mode, so
re-running the job after a partial apply is safe. ``--refresh`` recomputes
every bag instead, unioning the stored phrases the merge still supports.

    python scripts/backfill_required_words.py            # dry run (default)
    python scripts/backfill_required_words.py --dry-run  # same, spelled out
    python scripts/backfill_required_words.py --apply    # write the bags
    python scripts/backfill_required_words.py --refresh --apply  # recompute all
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import inspect, select  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.database_models import Chapter, Question  # noqa: E402
from app.tutor.pedagogy.slot_correction import merge_required_words  # noqa: E402


def _is_missing(row: Question) -> bool:
    return not row.required_words


def _is_compare(row: Question) -> bool:
    return (row.kind or "recall") == "compare"


def _chapter_languages(db) -> dict[str, str | None]:
    """Chapter id -> language in one select; a missing chapter maps to None."""
    try:
        bind = db.get_bind()
        if bind is None or not inspect(bind).has_table("chapters"):
            return {}
    except Exception:  # noqa: BLE001 - a table-less test engine has no map
        return {}
    return {
        row.id: row.language
        for row in db.scalars(select(Chapter)).all()
    }


def _bag(row: Question, languages: dict[str, str | None], *, refresh: bool) -> list[str]:
    extras = list(row.required_words or []) if refresh else None
    return merge_required_words(
        row.expected_answer,
        row.key_points or [],
        extras,
        languages.get(row.chapter_id),
    )


def _changes(db, languages: dict[str, str | None], *, refresh: bool):
    rows = list(db.scalars(select(Question).order_by(Question.id)).all())
    changes: list[tuple[Question, list[str] | None]] = []
    skipped_compare = 0
    for row in rows:
        if _is_compare(row):
            if refresh:
                if row.required_words is not None:
                    changes.append((row, None))
                else:
                    skipped_compare += 1
            elif _is_missing(row):
                skipped_compare += 1
            continue
        if not refresh and not _is_missing(row):
            continue
        bag = _bag(row, languages, refresh=refresh)
        if bag != row.required_words:
            changes.append((row, bag))
    return changes, skipped_compare


def _photo_bag(
    db, languages: dict[str, str | None], *, refresh: bool = False
) -> tuple[str, list[str]] | None:
    """The ``photo`` question's bag, stored when present else derived."""
    for row in db.scalars(select(Question).order_by(Question.id)).all():
        if "photo" not in (row.id or "").lower():
            continue
        if row.required_words and not refresh:
            return row.id, list(row.required_words)
        return row.id, _bag(row, languages, refresh=refresh)
    return None


def run_backfill(
    *, apply: bool = False, refresh: bool = False, session_factory=SessionLocal
) -> dict:
    """Report (and optionally write) bags for NULL/empty recall rows.

    With ``refresh``, every recall bag is recomputed (stored phrases ride
    along as extras the merge can keep or drop) and comparisons are nulled.
    """
    with session_factory() as db:
        languages = _chapter_languages(db)
        changes, skipped_compare = _changes(db, languages, refresh=refresh)
        summary = {
            "targets": len(changes),
            "skipped_compare": skipped_compare,
            "applied": 0,
            "dry_run": not apply,
        }
        if refresh:
            summary["refreshed"] = len(changes)
        photo = _photo_bag(db, languages, refresh=refresh)
        if photo is not None:
            summary["photo_question"] = photo[0]
            summary["photo_bag"] = photo[1]
        if apply:
            for row, bag in changes:
                row.required_words = list(bag) if bag is not None else None
            db.commit()
            summary["applied"] = len(changes)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Backfill questions.required_words from answers and key points."
    )
    parser.add_argument(
        "--apply", action="store_true", help="Write bags. Without this flag nothing is written."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report targets and the photo question's bag without writing (the default).",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Recompute every bag, keeping stored phrases the merge still supports.",
    )
    args = parser.parse_args()

    init_db()
    summary = run_backfill(apply=args.apply, refresh=args.refresh)
    print(json.dumps(summary, ensure_ascii=False))
    if photo_bag := summary.get("photo_bag"):
        print(f"{summary.get('photo_question')}: {photo_bag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
