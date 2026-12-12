"""Backfill the required-word bag on questions that do not have one yet.

The gap opened when ``questions.required_words`` landed: older rows hold
NULL. This job derives the bag from each row's own answer and key points
(the same derivation the runtime fallback uses, no model call) and writes
it back. Comparison questions stay NULL, matching how ingestion stores
them. Rows that already carry a bag are never touched, so re-running the
job after a partial apply is safe.

    python scripts/backfill_required_words.py            # dry run (default)
    python scripts/backfill_required_words.py --dry-run  # same, spelled out
    python scripts/backfill_required_words.py --apply    # write the bags
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.database_models import Question  # noqa: E402
from app.tutor.pedagogy.slot_correction import derive_required_words  # noqa: E402


def _is_missing(row: Question) -> bool:
    return not row.required_words


def _targets(db) -> tuple[list[Question], int]:
    rows = list(db.scalars(select(Question).order_by(Question.id)).all())
    targets = [
        row
        for row in rows
        if _is_missing(row) and (row.kind or "recall") != "compare"
    ]
    skipped_compare = sum(
        1 for row in rows if _is_missing(row) and (row.kind or "recall") == "compare"
    )
    return targets, skipped_compare


def _photo_bag(db) -> tuple[str, list[str]] | None:
    """The ``photo`` question's bag, stored when present else derived."""
    for row in db.scalars(select(Question).order_by(Question.id)).all():
        if "photo" not in (row.id or "").lower():
            continue
        if row.required_words:
            return row.id, list(row.required_words)
        return row.id, derive_required_words(row.expected_answer, row.key_points or [])
    return None


def run_backfill(*, apply: bool = False, session_factory=SessionLocal) -> dict:
    """Report (and optionally write) bags for NULL/empty recall rows."""
    with session_factory() as db:
        targets, skipped_compare = _targets(db)
        summary = {
            "targets": len(targets),
            "skipped_compare": skipped_compare,
            "applied": 0,
            "dry_run": not apply,
        }
        photo = _photo_bag(db)
        if photo is not None:
            summary["photo_question"] = photo[0]
            summary["photo_bag"] = photo[1]
        if apply:
            for row in targets:
                row.required_words = derive_required_words(
                    row.expected_answer, row.key_points or []
                )
            db.commit()
            summary["applied"] = len(targets)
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
    args = parser.parse_args()

    init_db()
    summary = run_backfill(apply=args.apply)
    print(json.dumps(summary, ensure_ascii=False))
    if photo_bag := summary.get("photo_bag"):
        print(f"{summary.get('photo_question')}: {photo_bag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
