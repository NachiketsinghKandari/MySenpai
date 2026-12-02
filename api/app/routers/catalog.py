from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import CurrentUser, DbSession
from ..models import Assignment, Chapter, Question, Subject, User
from ..schemas import ChapterDetail, ChapterStudy, HomeOut, SubjectOut
from ..serializers import (
    assignment_out,
    chapter_summary,
    current_classroom,
    home_out,
    question_out,
    study_question_out,
    subject_out,
)
from ..services import access

router = APIRouter(prefix="/api", tags=["catalog"])


def _published_chapter(chapter_id: str, db: Session, user: User) -> tuple[Chapter, Subject]:
    chapter = access.visible_chapter(db, user, chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found.")
    subject = db.get(Subject, chapter.subject_id)
    if not subject:
        raise HTTPException(status_code=500, detail="Chapter subject is missing.")
    return chapter, subject


def _assignment_for(db: Session, user: User, chapter_id: str) -> Assignment | None:
    classroom = current_classroom(db, user)
    if not classroom:
        return None
    return db.scalar(
        select(Assignment).where(
            Assignment.classroom_id == classroom.id,
            Assignment.chapter_id == chapter_id,
            Assignment.active.is_(True),
        )
    )


@router.get("/home", response_model=HomeOut)
def home(user: CurrentUser, db: DbSession) -> HomeOut:
    return home_out(db, user)


@router.get("/subjects", response_model=list[SubjectOut])
def subjects(user: CurrentUser, db: DbSession) -> list[SubjectOut]:
    rows = db.scalars(select(Subject).order_by(Subject.sort_order, Subject.name)).all()
    return [subject_out(row) for row in rows]


@router.get("/chapters/{chapter_id}", response_model=ChapterDetail)
def chapter_detail(chapter_id: str, user: CurrentUser, db: DbSession) -> ChapterDetail:
    chapter, subject = _published_chapter(chapter_id, db, user)
    questions = db.scalars(
        select(Question).where(Question.chapter_id == chapter.id).order_by(Question.number)
    ).all()
    assignment = _assignment_for(db, user, chapter.id)
    return ChapterDetail(
        chapter=chapter_summary(db, chapter),
        subject=subject_out(subject),
        questions=[question_out(question) for question in questions],
        assignment=assignment_out(assignment) if assignment else None,
    )


@router.get("/chapters/{chapter_id}/study", response_model=ChapterStudy)
def chapter_study(chapter_id: str, user: CurrentUser, db: DbSession) -> ChapterStudy:
    """The reading view: every question with its model answer and key points.

    This is deliberately separate from ``/chapters/{id}``. The live recitation
    payload must never carry the answer key; the learn surface is the one place
    where seeing the answer is the point.
    """
    chapter, subject = _published_chapter(chapter_id, db, user)
    questions = db.scalars(
        select(Question).where(Question.chapter_id == chapter.id).order_by(Question.number)
    ).all()
    assignment = _assignment_for(db, user, chapter.id)
    return ChapterStudy(
        chapter=chapter_summary(db, chapter),
        subject=subject_out(subject),
        questions=[study_question_out(question) for question in questions],
        assignment=assignment_out(assignment) if assignment else None,
    )
