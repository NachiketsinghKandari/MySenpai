"""Remove a seed chapter that was retired, but only while nothing depends on it.

A seeded database may already carry an old draft. Deleting it is only safe if no
student session, teacher assignment or uploaded material points at it; otherwise
the evidence would disappear from a real classroom.
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .database_models import (
    Assignment,
    Chapter,
    LearningSession,
    MaterialImage,
    Observation,
    Question,
    QuestionProgress,
    Turn,
)


def retire_orphan_chapter(db: Session, chapter_id: str) -> bool:
    """Delete a chapter and its questions when nothing references it.

    Returns True when the chapter was removed.
    """
    chapter = db.get(Chapter, chapter_id)
    if not chapter:
        return False
    for model, column in (
        (LearningSession, LearningSession.chapter_id),
        (Assignment, Assignment.chapter_id),
        (MaterialImage, MaterialImage.chapter_id),
    ):
        if db.scalar(select(model.id).where(column == chapter.id).limit(1)):
            return False
    questions = list(db.scalars(select(Question).where(Question.chapter_id == chapter.id)))
    for question in questions:
        db.execute(
            delete(QuestionProgress).where(QuestionProgress.question_id == question.id)
        )
        db.execute(delete(Turn).where(Turn.question_id == question.id))
        db.execute(delete(Observation).where(Observation.question_id == question.id))
        db.delete(question)
    db.delete(chapter)
    db.flush()
    return True
