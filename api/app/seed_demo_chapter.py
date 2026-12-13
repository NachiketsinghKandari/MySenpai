"""The demo chapter Meera assigns to Aryan.

Kept out of ``seed.py`` so the chapter/assignment wiring for the live demo does
not grow the main seed function past its size ratchet. The question bank lives
in ``seed_demo_questions.py``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from sqlalchemy.orm import Session

from .database_models import Assignment, Chapter, Classroom, User
from .seed_demo_questions import DEMO_QUESTIONS


def seed_demo_chapter(
    db: Session,
    teacher: User,
    classroom: Classroom,
    upsert_questions: Callable[[Session, Chapter, list[dict]], Any],
) -> Chapter:
    """Create or refresh the three-question demo chapter and its assignment."""
    chapter = db.get(Chapter, "chp-nutrition-demo")
    if not chapter:
        chapter = Chapter(
            id="chp-nutrition-demo",
            subject_id="sub-science-7",
            class_level="Class 7",
            title="Nutrition in Plants · demo",
            summary=(
                "Three questions for a live walkthrough: one clean answer, one half answer, "
                "one misconception."
            ),
            language="en",
            ncert_ref="Class 7 Science, Chapter 1",
            emoji="",
            published=True,
            sort_order=0,
        )
        db.add(chapter)
        db.flush()
    else:
        chapter.subject_id = "sub-science-7"
        chapter.language = chapter.language or "en"
    chapter.teacher_id = teacher.id
    chapter.visibility = "class"
    upsert_questions(db, chapter, DEMO_QUESTIONS)

    if not db.get(Assignment, "asg-nutrition-demo-7b"):
        now = datetime.now(timezone.utc)
        db.add(
            Assignment(
                id="asg-nutrition-demo-7b",
                classroom_id=classroom.id,
                chapter_id=chapter.id,
                title="Nutrition · 3-question demo",
                instructions=(
                    "Three questions. Answer out loud in your own words; I will read the "
                    "full answer and you will read it back."
                ),
                active=True,
                due_at=now + timedelta(days=2),
                created_at=now + timedelta(seconds=1),  # newest decides the home focus
            )
        )
    return chapter
