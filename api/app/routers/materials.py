"""Upload a wall of text or notebook photos; get a recitable chapter back.

Two steps so the student can review before anything is saved:

1. `POST /api/materials/extract` — returns the model's question/answer pairs.
2. `POST /api/materials/import` — creates the chapter and its questions.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ..deps import CurrentUser, DbSession
from ..models import Chapter, MaterialImage, Question, Subject
from ..services.llm import LLMError
from ..services.materials import (
    ExtractedQuestion,
    ExtractionResult,
    extract_questions,
    max_images,
    question_rows,
    store_images,
    transcribe_images,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/materials", tags=["materials"])


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    answer: str = Field(min_length=3, max_length=4000)
    key_points: list[str] = Field(default_factory=list, max_length=8)


class MaterialImageOut(BaseModel):
    object_key: str
    content_type: str
    byte_size: int
    original_name: str = ""


class ExtractOut(BaseModel):
    title: str
    questions: list[QuestionIn]
    source_chars: int
    upload_id: str = ""
    images: list[MaterialImageOut] = Field(default_factory=list)


class ImportRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    class_level: str = Field(default="Class 7", max_length=30)
    subject_id: str = Field(min_length=2, max_length=64)
    upload_id: str | None = Field(default=None, max_length=64)
    questions: list[QuestionIn] = Field(min_length=1, max_length=100)


class ImportOut(BaseModel):
    chapter_id: str
    title: str
    question_count: int
    image_count: int = 0


class MaterialLimitsOut(BaseModel):
    max_pages: int


@router.get("/limits", response_model=MaterialLimitsOut)
def material_limits(user: CurrentUser) -> MaterialLimitsOut:
    """One source of truth for the upload UI; the env sets the number."""
    return MaterialLimitsOut(max_pages=max_images())


@router.post("/extract", response_model=ExtractOut)
async def extract_material(
    user: CurrentUser,
    db: DbSession,
    text: str = Form(default=""),
    title: str = Form(default=""),
    files: list[UploadFile] = File(default_factory=list),
) -> ExtractOut:
    if not text.strip() and not files:
        raise HTTPException(status_code=400, detail="Paste the questions or add a photo.")
    limit = max_images()
    if len(files) > limit:
        raise HTTPException(
            status_code=400, detail=f"Add at most {limit} photos at a time."
        )

    images: list[tuple[bytes, str]] = []
    originals: list[tuple[bytes, str, str]] = []
    for upload in files:
        if not (upload.content_type or "").startswith("image/"):
            raise HTTPException(status_code=400, detail="Only image files can be read as photos.")
        data = await upload.read()
        mime = upload.content_type or "image/jpeg"
        images.append((data, mime))
        originals.append((data, mime, upload.filename or ""))

    # Persist the pages before the model sees them: if extraction or the
    # network fails, the child's notebook is still in R2/local storage.
    try:
        upload_id, stored = await store_images(originals, user_id=user.id)
    except LLMError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    for image in stored:
        db.add(
            MaterialImage(
                user_id=user.id,
                upload_id=upload_id,
                object_key=image.object_key,
                content_type=image.content_type,
                storage_backend=image.storage_backend,
                byte_size=image.byte_size,
                original_name=image.original_name,
            )
        )
    # Commit even when no images were stored: this ends the auth read
    # transaction before the vision/extraction calls, which can take minutes.
    db.commit()

    source = text.strip()
    try:
        if images:
            source = f"{source}\n\n{await transcribe_images(images)}".strip()
        result = await extract_questions(
            source, fallback_title=title.strip() or "Uploaded chapter"
        )
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return ExtractOut(
        title=result.title if not title.strip() else title.strip(),
        questions=[
            QuestionIn(question=item.question, answer=item.answer, key_points=item.key_points)
            for item in result.questions
        ],
        source_chars=result.source_chars,
        upload_id=upload_id,
        images=[
            MaterialImageOut(
                object_key=image.object_key,
                content_type=image.content_type,
                byte_size=image.byte_size,
                original_name=image.original_name,
            )
            for image in stored
        ],
    )


@router.post("/import", response_model=ImportOut)
def import_material(
    payload: ImportRequest,
    user: CurrentUser,
    db: DbSession,
) -> ImportOut:
    subject = db.get(Subject, payload.subject_id)
    if not subject:
        raise HTTPException(status_code=404, detail="That subject does not exist.")

    next_order = (
        db.scalar(
            select(func.max(Chapter.sort_order)).where(Chapter.subject_id == subject.id)
        )
        or 0
    ) + 1

    chapter = Chapter(
        subject_id=subject.id,
        class_level=payload.class_level or subject.class_level,
        title=payload.title.strip(),
        summary=f"{len(payload.questions)} questions from your notes.",
        published=True,
        # A teacher's upload is her class content. A student's upload is their
        # own; it must not join the global catalog the way it used to.
        teacher_id=user.id if user.role == "teacher" else None,
        created_by=user.id,
        visibility="class" if user.role == "teacher" else "personal",
        sort_order=int(next_order),
    )
    db.add(chapter)
    db.flush()

    result = ExtractionResult(
        title=chapter.title,
        questions=[
            ExtractedQuestion(
                question=q.question.strip(),
                answer=q.answer.strip(),
                key_points=[point.strip() for point in q.key_points if point.strip()],
            )
            for q in payload.questions
        ],
    )
    for row in question_rows(result):
        db.add(Question(chapter_id=chapter.id, **row))

    # The photos were stored before extraction; attach them to the chapter now
    # so a retry or a teacher review can find the original pages.
    image_count = 0
    if payload.upload_id:
        linked = db.scalars(
            select(MaterialImage).where(
                MaterialImage.upload_id == payload.upload_id,
                MaterialImage.user_id == user.id,
                MaterialImage.chapter_id.is_(None),
            )
        ).all()
        for image in linked:
            image.chapter_id = chapter.id
            image_count += 1

    db.commit()
    logger.info(
        "Imported chapter %s (%s) with %d questions and %d source image(s)",
        chapter.id,
        chapter.title,
        len(payload.questions),
        image_count,
    )
    return ImportOut(
        chapter_id=chapter.id,
        title=chapter.title,
        question_count=len(payload.questions),
        image_count=image_count,
    )


__all__ = ["router"]
