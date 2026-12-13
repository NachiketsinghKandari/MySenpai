"""The questions of one session, in the order the child meets them.

Leaf module (models/SQLAlchemy only): chapter sessions historically ordered
by ``Question.number`` within the chapter, while a review set spans chapters
and has no shared numbering. ``QuestionProgress.position`` (0-based, NULL on
rows created before stamping began) is therefore the primary order and
``Question.number`` the fallback, so existing call sites are not rewired
until review session creation lands.
"""

from __future__ import annotations

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from .database_models import Chapter, LearningSession, Question, QuestionProgress, Subject


def ordered_session_questions(db: Session, session: LearningSession) -> list[Question]:
    """Questions practised in ``session``, position first (NULLs last)."""
    nulls_last = case((QuestionProgress.position.is_(None), 1), else_=0)
    rows = db.execute(
        select(Question)
        .join(QuestionProgress, QuestionProgress.question_id == Question.id)
        .join(Chapter, Chapter.id == Question.chapter_id)
        .join(Subject, Subject.id == Chapter.subject_id)
        .where(QuestionProgress.session_id == session.id)
        .order_by(nulls_last, QuestionProgress.position, Question.number, Question.id)
    ).scalars().all()
    return list(rows)
