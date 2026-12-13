"""One reader for the ordered questions of one session.

Chapter sessions walk the chapter's authored order (``Question.number``).
Review sessions (``kind="review"``, migration 0011) walk the snapshot they
were created with: each question's ``QuestionProgress.position`` stamps the
order at creation, falling back to ``Question.number`` for rows that predate
positions. Every reader that used to query
``Question.chapter_id == session.chapter_id`` goes through here, so a review
session's NULL chapter cannot send a reader hunting for a missing chapter.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .database_models import LearningSession, Question, QuestionProgress


def session_questions(db: Session, session: LearningSession) -> list[Question]:
    """The session's questions in the order the tutor asks them."""
    if session.kind != "review":
        if not session.chapter_id:
            return []
        return list(
            db.scalars(
                select(Question)
                .where(Question.chapter_id == session.chapter_id)
                .order_by(Question.number)
            ).all()
        )
    return list(
        db.scalars(
            select(Question)
            .join(QuestionProgress, QuestionProgress.question_id == Question.id)
            .where(QuestionProgress.session_id == session.id)
            .order_by(
                func.coalesce(QuestionProgress.position, Question.number),
                Question.number,
            )
        ).all()
    )
