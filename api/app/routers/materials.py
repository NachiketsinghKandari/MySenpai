"""Upload a wall of text or notebook photos; get a recitable chapter back.

Two steps so the student can review before anything is saved:

1. `POST /api/materials/extract` — returns the model's question/answer pairs.
2. `POST /api/materials/import` — creates the chapter and its questions.
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ..dependencies import CurrentUser, DbSession
from ..database import SessionLocal
from ..database_models import Chapter, MaterialImage, Question, Subject, UploadJob
from ..settings import get_settings
from ..content.enrichment import enrich_question
from ..api_schemas import (
    ChapterGroupOut,
    ComparisonOut,
    ComparisonSideOut,
    ExtractedQuestionOut,
    GlossaryPairOut,
    PageSegregationOut,
    RecitationUnitOut,
)
from ..platform.llm_client import LLMError
from ..content.ingestion import (
    Comparison,
    ExtractedQuestion,
    detect_language,
    extract_questions,
    max_images,
    parse_comparison,
    store_images,
    transcribe_images,
)
from ..content.material_pipeline import (
    PageInfo,
    enrich_material,
    rasterize_pdf,
    split_page_transcripts,
)
from ..content.question_write import apply_question_content, chunk_for
from ..content.unit_import import import_recitation_unit
from ..tutor.language.registry import profile_for
from ..tutor.text_utils import normalize

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/materials", tags=["materials"])


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=1500)
    # One-character answers are real cloze answers ("a", "in"); blank answers
    # are rejected by _validate_import_question below.
    answer: str = Field(min_length=1, max_length=24000)
    key_points: list[str] = Field(default_factory=list, max_length=8)
    required_words: list[str] = Field(default_factory=list, max_length=15)
    source_question: str = Field(default="", max_length=1500)
    source_answer: str = Field(default="", max_length=24000)
    needs_review: bool = False
    comparison: ComparisonOut | None = None
    kind: str = Field(default="recall", max_length=20)
    accepts: list[str] = Field(default_factory=list, max_length=8)
    source_key_points: list[str] = Field(default_factory=list, max_length=8)
    source_required_words: list[str] = Field(default_factory=list, max_length=15)
    page_index: int = 0


class MaterialImageOut(BaseModel):
    object_key: str
    content_type: str
    byte_size: int
    original_name: str = ""
    page_index: int = 0
    page_kind: str = "unknown"
    discarded: bool = False


class ExtractOut(BaseModel):
    title: str
    questions: list[ExtractedQuestionOut]
    source_chars: int
    upload_id: str = ""
    images: list[MaterialImageOut] = Field(default_factory=list)
    # Second-stage pipeline results: textbook source of truth, its kind,
    # word meanings, recitation units, and per-page segregation. Questions
    # carry corrected text with the handwritten original in `source_*`.
    textbook_text: str = ""
    content_kind: str = ""
    glossary: list[GlossaryPairOut] = Field(default_factory=list)
    units: list[RecitationUnitOut] = Field(default_factory=list)
    pages: list[PageSegregationOut] = Field(default_factory=list)
    chapters: list[ChapterGroupOut] = Field(default_factory=list)


class ImportRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    class_level: str = Field(default="Class 7", max_length=30)
    subject_id: str = Field(min_length=2, max_length=64)
    upload_id: str | None = Field(default=None, max_length=64)
    questions: list[QuestionIn] = Field(min_length=1, max_length=300)
    textbook_text: str = Field(default="", max_length=180000)
    content_kind: str = Field(default="", max_length=20)
    glossary: list[GlossaryPairOut] = Field(default_factory=list, max_length=600)
    units: list[RecitationUnitOut] = Field(default_factory=list, max_length=120)
    discarded_page_indexes: list[int] = Field(default_factory=list, max_length=60)


class ImportOut(BaseModel):
    chapter_id: str
    title: str
    question_count: int
    image_count: int = 0
    language: str
    warning: str = ""
    unit_count: int = 0


class MaterialLimitsOut(BaseModel):
    max_pages: int


def _comparison_out(comparison: Comparison | None) -> ComparisonOut | None:
    if comparison is None:
        return None
    return ComparisonOut(
        left=ComparisonSideOut(
            label=comparison.left.label,
            points=list(comparison.left.points),
        ),
        right=ComparisonSideOut(
            label=comparison.right.label,
            points=list(comparison.right.points),
        ),
    )


def _comparison_in(comparison: ComparisonOut | None) -> Comparison | None:
    if comparison is None:
        return None
    return parse_comparison(comparison.model_dump())


def _exercise_kind(question: str) -> str:
    return "cloze" if re.search(r"\bdash\b", question or "", re.IGNORECASE) else "transform"


def _question_out(item: ExtractedQuestion, kind: str = "recall") -> ExtractedQuestionOut:
    return ExtractedQuestionOut(
        question=item.question,
        answer=item.answer,
        key_points=item.key_points,
        required_words=item.required_words,
        source_question=item.source_question,
        source_answer=item.source_answer,
        needs_review=item.needs_review,
        comparison=_comparison_out(item.comparison),
        kind=kind,
        accepts=list(item.accepts),
        source_key_points=list(item.source_key_points),
        source_required_words=list(item.source_required_words),
        page_index=item.page_index,
    )


def _validate_import_question(question: QuestionIn, index: int) -> None:
    # A blank prompt passes Pydantic's length check when it is only spaces.
    # The UI asks the teacher to write it; this is the server-side backstop.
    if not question.question.strip():
        raise HTTPException(
            status_code=400,
            detail=f"Question {index} has no written question. Write it before saving.",
        )
    if not question.answer.strip():
        raise HTTPException(
            status_code=400,
            detail=f"Question {index} has no answer. Add the answer before saving.",
        )
    if question.comparison is not None and (
        not question.comparison.left.label.strip()
        or not question.comparison.right.label.strip()
        or not any(point.strip() for point in question.comparison.left.points)
        or not any(point.strip() for point in question.comparison.right.points)
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Question {index} has an incomplete comparison. "
                "Name both sides and give each side at least one point."
            ),
        )
    if question.comparison is not None:
        for side in (question.comparison.left, question.comparison.right):
            seen: set[str] = set()
            for point in side.points:
                text = point.strip()
                if not text:
                    continue
                if normalize(text) in seen:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Question {index} repeats the point '{text}' on one "
                            "side of the comparison. Write each point once."
                        ),
                    )
                seen.add(normalize(text))
        return
    points = [point.strip() for point in question.key_points if point.strip()]
    if not points:
        raise HTTPException(
            status_code=400,
            detail=f"Question {index} has no key points. Add at least one.",
        )
    seen_points: set[str] = set()
    for point in points:
        if normalize(point) in seen_points:
            raise HTTPException(
                status_code=400,
                detail=f"Question {index} repeats the key point '{point}'.",
            )
        seen_points.add(normalize(point))


def _import_question(
    db, chapter: Chapter, q_in: QuestionIn, language: str, number: int
) -> Question:
    question = Question(chapter_id=chapter.id, number=number, origin="upload")
    db.add(question)
    # Cloze alternatives are spellings of the one tested word: a single chunk
    # whose accepts list the printed options, not separate required points.
    recall_chunks = None
    if q_in.kind == "cloze" and q_in.accepts:
        chunk = chunk_for(q_in.answer.strip())
        merged = [chunk["spoken"], *[value.strip() for value in q_in.accepts if value.strip()]]
        chunk["accepts"] = list(dict.fromkeys(merged))[:8]
        recall_chunks = [chunk]
    try:
        apply_question_content(
            db,
            question,
            chapter_language=language,
            prompt=q_in.question.strip(),
            answer=q_in.answer.strip(),
            key_points=[point.strip() for point in q_in.key_points if point.strip()][:8],
            comparison=_comparison_in(q_in.comparison),
            recall_chunks=recall_chunks,
            required_words_extras=q_in.required_words,
            traps=[],
            follow_up=None,
            variants={},
            origin="upload",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if q_in.kind in ("cloze", "transform", "recite"):
        question.kind = q_in.kind
    return question


async def _enrich_imported_questions(
    chapter_id: str, question_ids: list[str]
) -> None:
    """Fill derived fields on freshly imported questions, best-effort.

    Runs as a background task after the import response: enrichment is
    optional polish and must not hold the Save response (or invite a
    duplicate retry) for minutes of LLM calls.
    """
    settings = get_settings()
    if not settings.enrichment_enabled or not settings.llm_ready:
        logger.info(
            "Skipping enrichment for chapter %s: disabled or LLM not ready",
            chapter_id,
        )
        return
    if not question_ids:
        return
    semaphore = asyncio.Semaphore(3)

    async def run_one(question_id: str):
        async with semaphore:
            with SessionLocal() as db:
                question = db.get(Question, question_id)
                fresh_chapter = db.get(Chapter, chapter_id)
                if question is None or fresh_chapter is None:
                    return None
                return await enrich_question(
                    db, question, fresh_chapter, settings=settings
                )

    results = await asyncio.gather(
        *(run_one(question_id) for question_id in question_ids),
        return_exceptions=True,
    )
    admitted = {"variants": 0, "accepts": 0, "traps": 0, "implied_by": 0}
    rejected = {"variants": 0, "accepts": 0, "traps": 0, "implied_by": 0}
    failures = 0
    for result in results:
        if isinstance(result, Exception):
            failures += 1
            logger.warning(
                "Import enrichment failed for chapter %s: %r", chapter_id, result
            )
        elif result is not None:
            for key in admitted:
                admitted[key] += int(result.admitted.get(key, 0))
                rejected[key] += int(result.rejected.get(key, 0))
    logger.info(
        "Import enrichment for chapter %s: admitted=%s rejected=%s failed=%d",
        chapter_id,
        admitted,
        rejected,
        failures,
    )


@router.get("/limits", response_model=MaterialLimitsOut)
def material_limits(user: CurrentUser) -> MaterialLimitsOut:
    """One source of truth for the upload UI; the env sets the number."""
    return MaterialLimitsOut(max_pages=max_images())


async def _read_image_uploads(
    files: list[UploadFile], limit: int
) -> tuple[list[tuple[bytes, str]], list[tuple[bytes, str, str]]]:
    """Read photo uploads; PDF files are rasterized into page images."""
    images: list[tuple[bytes, str]] = []
    originals: list[tuple[bytes, str, str]] = []

    def add_page(data: bytes, mime: str, name: str) -> None:
        images.append((data, mime))
        originals.append((data, mime, name))
        if len(images) > limit:
            raise HTTPException(
                status_code=400, detail=f"Add at most {limit} pages at a time."
            )

    for upload in files:
        data = await upload.read()
        filename = upload.filename or ""
        if (upload.content_type or "") == "application/pdf" or filename.lower().endswith(".pdf"):
            try:
                # Rendering is CPU-bound; keep it off the event loop so live
                # voice sessions are not stalled by a 60-page PDF.
                pages = await asyncio.to_thread(rasterize_pdf, data, max_pages=limit)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            stem = filename[:-4] if filename.lower().endswith(".pdf") else "document"
            for number, (page_bytes, mime) in enumerate(pages, start=1):
                add_page(page_bytes, mime, f"{stem} page {number}")
        elif (upload.content_type or "").startswith("image/"):
            add_page(data, upload.content_type or "image/jpeg", filename)
        else:
            raise HTTPException(
                status_code=400, detail="Only image and PDF files can be read as pages."
            )
    return images, originals


def _persist_page_results(db, upload_id: str, pages: list[PageInfo]) -> None:
    """Attach each page transcript and segregation verdict to its stored row."""
    rows = db.scalars(
        select(MaterialImage).where(MaterialImage.upload_id == upload_id)
    ).all()
    by_index = {row.page_index: row for row in rows}
    for page in pages:
        row = by_index.get(page.index)
        if row is None:
            continue
        row.transcript = page.transcript or None
        row.page_kind = page.kind
        row.chapter_key = page.chapter_key or None
    db.commit()


async def _run_extract(
    db,
    *,
    text: str,
    title: str,
    images: list,
    stored: list,
    upload_id: str,
    language_hint: str | None,
    subject_code: str | None,
) -> ExtractOut:
    """Transcribe, extract, enrich, and package one upload for teacher review."""
    source = text.strip()
    page_transcripts: list[str] = []
    try:
        if images:
            transcript = await transcribe_images(images, language=language_hint)
            page_transcripts = split_page_transcripts(transcript)
            source = f"{source}\n\n{transcript}".strip()
        result = await extract_questions(
            source,
            fallback_title=title.strip() or "Uploaded chapter",
            language=language_hint,
            subject_code=subject_code,
        )
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    # Segregate textbook vs notes, correct notes against the textbook, and
    # split recitation units. Each step falls back to the older behaviour
    # when the model cannot answer, so this never blocks extraction.
    enriched = await enrich_material(page_transcripts or [source], result.questions)
    if images and upload_id:
        _persist_page_results(db, upload_id, enriched.pages)
    return _build_extract_out(title, result, enriched, stored, upload_id)


def _build_extract_out(title, result, enriched, stored, upload_id) -> ExtractOut:
    """Package extraction + enrichment results for the teacher review screen."""
    kind_by_index = {page.index: page.kind for page in enriched.pages}
    return ExtractOut(
        title=result.title if not title.strip() else title.strip(),
        questions=[
            *[_question_out(item) for item in enriched.questions],
            *[
                _question_out(item, kind=_exercise_kind(item.question))
                for item in enriched.exercises
            ],
        ],
        source_chars=result.source_chars,
        upload_id=upload_id,
        images=[
            MaterialImageOut(
                object_key=image.object_key,
                content_type=image.content_type,
                byte_size=image.byte_size,
                original_name=image.original_name,
                page_index=position,
                page_kind=kind_by_index.get(position, "unknown"),
            )
            for position, image in enumerate(stored, start=1)
        ],
        textbook_text=enriched.textbook_text,
        content_kind=enriched.content_kind,
        glossary=[
            GlossaryPairOut(word=pair.word, meaning=pair.meaning) for pair in enriched.glossary
        ],
        units=[
            RecitationUnitOut(label=unit.label, lines=unit.lines) for unit in enriched.units
        ],
        pages=[
            PageSegregationOut(
                page_index=page.index,
                kind=page.kind,
                suggested_discard=page.kind == "stray",
                chapter_key=page.chapter_key,
            )
            for page in enriched.pages
        ],
        chapters=[
            ChapterGroupOut(
                key=group.key, page_indexes=group.page_indexes, is_primary=group.is_primary
            )
            for group in enriched.chapters
        ],
    )


async def _prepare_upload(db, user, files: list[UploadFile]):
    """Read, store, and register one upload's pages before any model call."""
    images, originals = await _read_image_uploads(files, max_images())
    # Persist the pages before the model sees them: if extraction or the
    # network fails, the child's notebook is still in R2/local storage.
    try:
        upload_id, stored = await store_images(originals, user_id=user.id)
    except LLMError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    for position, image in enumerate(stored, start=1):
        db.add(
            MaterialImage(
                user_id=user.id,
                upload_id=upload_id,
                object_key=image.object_key,
                content_type=image.content_type,
                storage_backend=image.storage_backend,
                byte_size=image.byte_size,
                original_name=image.original_name,
                page_index=position,
            )
        )
    # Commit even when no images were stored: this ends the auth read
    # transaction before the vision/extraction calls, which can take minutes.
    db.commit()
    return upload_id, stored, images


@router.post("/extract", response_model=ExtractOut)
async def extract_material(
    user: CurrentUser,
    db: DbSession,
    text: str = Form(default=""),
    title: str = Form(default=""),
    subject_id: str = Form(default=""),
    files: list[UploadFile] = File(default_factory=list),  # noqa: B008
) -> ExtractOut:
    if not text.strip() and not files:
        raise HTTPException(status_code=400, detail="Paste the questions or add a photo.")
    upload_id, stored, images = await _prepare_upload(db, user, files)
    language_hint, subject_code = _extract_hints(db, subject_id)

    return await _run_extract(
        db,
        text=text,
        title=title,
        images=images,
        stored=stored,
        upload_id=upload_id,
        language_hint=language_hint,
        subject_code=subject_code,
    )


class ExtractJobOut(BaseModel):
    job_id: str
    upload_id: str = ""
    status: str


class ExtractJobStatusOut(BaseModel):
    job_id: str
    upload_id: str = ""
    status: str
    stage: str = ""
    error: str = ""
    result: ExtractOut | None = None


async def _run_extract_job(
    job_id: str,
    *,
    upload_id: str,
    text: str,
    title: str,
    subject_id: str,
    images: list,
    stored: list,
) -> None:
    """Run one queued extraction in the background and record its outcome."""
    with SessionLocal() as db:
        job = db.get(UploadJob, job_id)
        if job is None:
            return
        job.status = "running"
        job.stage = "reading"
        db.commit()
        language_hint, subject_code = _extract_hints(db, subject_id)
        try:
            out = await _run_extract(
                db,
                text=text,
                title=title,
                images=images,
                stored=stored,
                upload_id=upload_id,
                language_hint=language_hint,
                subject_code=subject_code,
            )
        except Exception as exc:  # noqa: BLE001 - record any failure for polling
            job.status = "failed"
            job.stage = "failed"
            job.error = str(getattr(exc, "detail", exc))[:500]
            db.commit()
            logger.warning("Extract job %s failed: %s", job_id, exc)
            return
        job.result = out.model_dump()
        job.status = "done"
        job.stage = "done"
        db.commit()


@router.post("/extract-job", response_model=ExtractJobOut)
async def extract_material_job(
    user: CurrentUser,
    db: DbSession,
    background_tasks: BackgroundTasks,
    text: str = Form(default=""),
    title: str = Form(default=""),
    subject_id: str = Form(default=""),
    files: list[UploadFile] = File(default_factory=list),  # noqa: B008
) -> ExtractJobOut:
    if not text.strip() and not files:
        raise HTTPException(status_code=400, detail="Paste the questions or add a photo.")
    upload_id, stored, images = await _prepare_upload(db, user, files)
    job = UploadJob(user_id=user.id, upload_id=upload_id, status="queued", stage="queued")
    db.add(job)
    db.commit()
    db.refresh(job)
    background_tasks.add_task(
        _run_extract_job,
        job.id,
        upload_id=upload_id,
        text=text,
        title=title,
        subject_id=subject_id,
        images=images,
        stored=stored,
    )
    return ExtractJobOut(job_id=job.id, upload_id=upload_id, status=job.status)


@router.get("/extract-jobs/{job_id}", response_model=ExtractJobStatusOut)
def extract_job_status(job_id: str, user: CurrentUser, db: DbSession) -> ExtractJobStatusOut:
    job = db.get(UploadJob, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status_code=404, detail="That upload job does not exist.")
    # A restart strands queued/running rows forever; expire them on read so
    # the teacher gets a clear failure instead of an endless wait.
    if job.status in {"queued", "running"} and job.updated_at is not None:
        updated = job.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - updated).total_seconds() > 2700:
            job.status = "failed"
            job.stage = "failed"
            job.error = "This upload was interrupted. Try again."
            db.commit()
    return ExtractJobStatusOut(
        job_id=job.id,
        upload_id=job.upload_id or "",
        status=job.status,
        stage=job.stage or "",
        error=job.error or "",
        result=ExtractOut(**job.result) if job.result else None,
    )


_SUBJECT_LANGUAGE_BY_CODE = {"ENG": "en", "HIN": "hi", "MAR": "mr"}


def _extract_hints(db, subject_id: str) -> tuple[str | None, str | None]:
    """Prompt hints from the chosen subject; an unknown id is ignored, never fatal."""
    if not (subject_id or "").strip():
        return None, None
    subject = db.get(Subject, subject_id)
    if not subject:
        logger.warning("Unknown subject_id %s on extract; continuing without hints", subject_id)
        return None, None
    language = _SUBJECT_LANGUAGE_BY_CODE.get(subject.code) if subject.is_language else None
    return language, subject.code


def _detect_import_language(
    subject: Subject, questions: list[QuestionIn]
) -> tuple[str, str]:
    """Detect the chapter language and warn when it fights the subject.

    The detected language still wins for the chapter; the warning only tells
    the teacher the subject and the copied text disagree.
    """
    language = detect_language(
        "\n".join(f"{question.question} {question.answer}" for question in questions)
    )
    implied = _SUBJECT_LANGUAGE_BY_CODE.get(subject.code) if subject.is_language else None
    if implied is None or implied == language:
        return language, ""
    label = profile_for(language).label
    warning = (
        f"These questions look like {label}, but the subject is {subject.name}. "
        f"The chapter was saved as {label}; change the subject or the chapter "
        "language if that is wrong."
    )
    return language, warning


def _link_uploaded_images(db, user, payload: ImportRequest, chapter: Chapter) -> int:
    """Attach the stored upload pages to the new chapter; return the kept count."""
    if not payload.upload_id:
        return 0
    linked = db.scalars(
        select(MaterialImage).where(
            MaterialImage.upload_id == payload.upload_id,
            MaterialImage.user_id == user.id,
            MaterialImage.chapter_id.is_(None),
        )
    ).all()
    discarded = set(payload.discarded_page_indexes)
    kept = 0
    for image in linked:
        image.chapter_id = chapter.id
        if image.page_index in discarded:
            image.discarded = True
        else:
            kept += 1
    return kept


@router.post("/import", response_model=ImportOut)
async def import_material(
    payload: ImportRequest,
    user: CurrentUser,
    db: DbSession,
    background_tasks: BackgroundTasks,
) -> ImportOut:
    subject = db.get(Subject, payload.subject_id)
    if not subject:
        raise HTTPException(status_code=404, detail="That subject does not exist.")

    for index, question in enumerate(payload.questions, start=1):
        _validate_import_question(question, index)
    if payload.content_kind and payload.content_kind not in ("prose", "poem"):
        raise HTTPException(status_code=400, detail="Content kind must be prose or poem.")

    next_order = (
        db.scalar(
            select(func.max(Chapter.sort_order)).where(Chapter.subject_id == subject.id)
        )
        or 0
    ) + 1

    language, warning = _detect_import_language(subject, payload.questions)

    chapter = Chapter(
        subject_id=subject.id,
        class_level=payload.class_level or subject.class_level,
        title=payload.title.strip(),
        summary=f"{len(payload.questions)} questions from your notes.",
        language=language,
        published=True,
        # A teacher's upload is her class content. A student's upload is their
        # own; it must not join the global catalog the way it used to.
        teacher_id=user.id if user.role == "teacher" else None,
        created_by=user.id,
        visibility="class" if user.role == "teacher" else "personal",
        sort_order=int(next_order),
        textbook_text=payload.textbook_text.strip() or None,
        content_kind=payload.content_kind or None,
        glossary=[
            {"word": pair.word.strip(), "meaning": pair.meaning.strip()}
            for pair in payload.glossary
            if pair.word.strip() and pair.meaning.strip()
        ],
    )
    db.add(chapter)
    db.flush()

    created: list[Question] = []
    for number, q_in in enumerate(payload.questions, start=1):
        created.append(_import_question(db, chapter, q_in, language, number))

    unit_count = 0
    for unit in payload.units:
        unit_count += import_recitation_unit(
            db, chapter, unit, language, len(payload.questions) + unit_count + 1
        )

    # The photos were stored before extraction; attach them to the chapter now
    # so a retry or a teacher review can find the original pages.
    image_count = _link_uploaded_images(db, user, payload, chapter)

    db.commit()
    logger.info(
        "Imported chapter %s (%s) with %d questions and %d source image(s)",
        chapter.id,
        chapter.title,
        len(payload.questions),
        image_count,
    )
    if warning:
        logger.warning(
            "Import language mismatch on chapter %s: subject %s (%s) vs detected %s",
            chapter.id,
            subject.code,
            subject.name,
            language,
        )
    background_tasks.add_task(
        _enrich_imported_questions,
        chapter.id,
        [question.id for question in created if question.id],
    )
    return ImportOut(
        chapter_id=chapter.id,
        title=chapter.title,
        question_count=len(payload.questions),
        image_count=image_count,
        language=language,
        warning=warning,
        unit_count=unit_count,
    )


__all__ = ["router"]
