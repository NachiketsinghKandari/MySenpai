"""Rebuild spaced-review states by replaying completed sessions.

    python -m app.review_backfill
    python -m app.review_backfill --dry-run

Delete-and-replay: every existing state is removed, then each completed
session (oldest completion first) re-applies the ladder from its stored
progress. Running it twice yields identical states, so it is safe to rerun
after a partial failure. Bounded on purpose: the whole table is rebuilt
from journal entries (sessions/progress) that already exist.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .database import SessionLocal, init_db
from .database_models import LearningSession, QuestionReviewState
from .tutor.pedagogy.review_state import outcomes_for_session, upsert_review_states

logger = logging.getLogger("mysenpai.review_backfill")


def _completed_sessions(db: Session) -> list[LearningSession]:
    return list(
        db.scalars(
            select(LearningSession)
            .where(
                LearningSession.status == "completed",
                LearningSession.completed_at.is_not(None),
            )
            .order_by(
                LearningSession.completed_at,
                LearningSession.started_at,
                LearningSession.id,
            )
        ).all()
    )


def run_backfill(db: Session, *, dry_run: bool = False) -> dict:
    """Replay completed sessions into ``question_review_states``."""
    sessions = _completed_sessions(db)
    plans = []
    for session in sessions:
        outcomes = outcomes_for_session(db, session)
        if outcomes:
            plans.append((session, outcomes))

    summary = {
        "sessions": len(plans),
        "outcomes": sum(len(outcomes) for _, outcomes in plans),
        "states": 0,
    }
    if dry_run:
        print(json.dumps(summary, ensure_ascii=False))
        return summary

    db.execute(delete(QuestionReviewState))
    db.commit()
    touched: set[str] = set()
    for session, outcomes in plans:
        states = upsert_review_states(db, session, outcomes, session.completed_at)
        touched.update(state.question_id for state in states)
        db.commit()
    summary["states"] = len(touched)
    print(json.dumps(summary, ensure_ascii=False))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Rebuild spaced-review states from completed sessions."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Report what would replay; write nothing."
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)

    init_db()
    with SessionLocal() as db:
        run_backfill(db, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
