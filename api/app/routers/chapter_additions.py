"""Narration paragraphs, speech/debate practice, student submissions."""

from __future__ import annotations

import re

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update

from ..api_schemas import GlossaryPairOut, RecitationUnitOut
from ..content.import_apply import (
    _apply_textbook_glossary,
    _import_payload_items,
    _next_number,
    _validate_payload,
    _validated_modes,
)
from ..content.ingestion import detect_language, transcribe_images
from ..content.question_write import apply_question_content
from ..content.unit_import import speech_parts
from ..core import authorization as access
from ..database_models import Chapter, ChapterSubmission, Question, Subject, User
from ..dependencies import CurrentUser, DbSession
from ..platform.llm_client import LLMError
from .materials import ImportRequest, QuestionIn, _prepare_upload

router = APIRouter(prefix="/api/materials", tags=["materials"])

def _narration_paragraphs(textbook_text: str) -> list[str]:
    """Textbook blocks chunked at word boundaries for listen-aloud playback."""
    paragraphs: list[str] = []
    for block in re.split(r"\n\s*\n", textbook_text or ""):
        cleaned = " ".join(block.split())
        if not cleaned:
            continue
        current = ""
        for word in cleaned.split():
            trial = f"{current} {word}".strip()
            if len(trial) > 800 and current:
                paragraphs.append(current)
                current = word
            else:
                current = trial
        if current:
            paragraphs.append(current)
    return paragraphs


class NarrationOut(BaseModel):
    chapter_id: str
    title: str
    paragraphs: list[str] = Field(default_factory=list)


@router.get("/chapters/{chapter_id}/narration", response_model=NarrationOut)
def chapter_narration(chapter_id: str, user: CurrentUser, db: DbSession) -> NarrationOut:
    """The chapter's textbook text as listenable paragraphs (all subjects)."""
    chapter = access.visible_chapter(db, user, chapter_id)
    if chapter is None:
        raise HTTPException(status_code=404, detail="That chapter does not exist.")
    return NarrationOut(
        chapter_id=chapter.id,
        title=chapter.title,
        paragraphs=_narration_paragraphs(chapter.textbook_text or ""),
    )


class SpeechRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    text: str = Field(min_length=20, max_length=120000)
    subject_id: str | None = Field(default=None, max_length=64)
    chapter_id: str | None = Field(default=None, max_length=64)


class SpeechOut(BaseModel):
    chapter_id: str
    title: str
    part_count: int


def _speech_chapter(db, user: User, *, title: str, subject_id, chapter_id, language: str):
    """The chapter a speech attaches to: the teacher's own, or a fresh one."""
    if chapter_id:
        chapter = access.visible_chapter(db, user, chapter_id)
        if chapter is None:
            raise HTTPException(status_code=404, detail="That chapter does not exist.")
        if chapter.teacher_id != user.id:
            raise HTTPException(
                status_code=403,
                detail="Student speeches are saved privately. Leave the chapter blank.",
            )
        return chapter
    subject = db.get(Subject, subject_id) if subject_id else None
    if subject is None:
        raise HTTPException(status_code=400, detail="Choose a subject for the speech.")
    next_order = (
        db.scalar(
            select(func.max(Chapter.sort_order)).where(Chapter.subject_id == subject.id)
        )
        or 0
    ) + 1
    chapter = Chapter(
        subject_id=subject.id,
        class_level=subject.class_level,
        title=title.strip(),
        summary="A speech to practise out loud.",
        language=language,
        published=True,
        teacher_id=user.id if user.role == "teacher" else None,
        created_by=user.id,
        visibility="class" if user.role == "teacher" else "personal",
        sort_order=int(next_order),
    )
    db.add(chapter)
    db.flush()
    return chapter


def _create_speech(
    db, user: User, *, title: str, text: str, subject_id: str | None, chapter_id: str | None
) -> SpeechOut:
    """Segment speech/debate text into kind=speech questions on a chapter.

    Teacher speeches attach to their own chapter and are shared with the
    class; student speeches live in a private personal chapter (or are
    rejected when aimed at someone else's chapter).
    """
    parts = speech_parts(text)
    if not parts:
        raise HTTPException(status_code=400, detail="Write or upload the speech first.")
    language = detect_language(text) or "en"
    chapter = _speech_chapter(
        db, user, title=title, subject_id=subject_id, chapter_id=chapter_id, language=language
    )
    number = _next_number(db, chapter.id)
    for prompt, lines, points in parts:
        question = Question(
            chapter_id=chapter.id, number=number, origin="upload", section="speech"
        )
        number += 1
        db.add(question)
        try:
            apply_question_content(
                db,
                question,
                chapter_language=chapter.language or language,
                prompt=prompt,
                answer="\n".join(lines)[:24000],
                key_points=points[:8] or [lines[0][:120]],
                comparison=None,
                required_words_extras=[],
                traps=[],
                follow_up=None,
                variants={},
                origin="upload",
            )
        except ValueError as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        question.kind = "speech"
    db.commit()
    return SpeechOut(chapter_id=chapter.id, title=chapter.title, part_count=len(parts))


@router.post("/import-speech", response_model=SpeechOut)
def import_speech(payload: SpeechRequest, user: CurrentUser, db: DbSession) -> SpeechOut:
    """Create speech/debate practice from typed or pasted text."""
    return _create_speech(
        db,
        user,
        title=payload.title,
        text=payload.text,
        subject_id=payload.subject_id,
        chapter_id=payload.chapter_id,
    )


@router.post("/import-speech-pages", response_model=SpeechOut)
async def import_speech_pages(
    user: CurrentUser,
    db: DbSession,
    title: str = Form(...),
    subject_id: str = Form(default=""),
    chapter_id: str = Form(default=""),
    files: list[UploadFile] = File(default_factory=list),  # noqa: B008
) -> SpeechOut:
    """Create speech/debate practice from photographed pages or a PDF."""
    if not files:
        raise HTTPException(status_code=400, detail="Add a photo of the speech pages.")
    _upload_id, _stored, images = await _prepare_upload(db, user, files)
    try:
        text = await transcribe_images(images)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return _create_speech(
        db,
        user,
        title=title,
        text=text,
        subject_id=subject_id or None,
        chapter_id=chapter_id or None,
    )


class SubmissionRequest(BaseModel):
    chapter_id: str = Field(max_length=64)
    payload: ImportRequest


class SubmissionOut(BaseModel):
    id: str
    chapter_id: str
    status: str
    student_name: str = ""
    question_count: int = 0


class SubmissionDetailOut(SubmissionOut):
    """The submitted content itself, for the chapter teacher's review."""

    title: str = ""
    textbook_text: str = ""
    content_kind: str = ""
    questions: list[QuestionIn] = Field(default_factory=list)
    curveball: list[QuestionIn] = Field(default_factory=list)
    units: list[RecitationUnitOut] = Field(default_factory=list)
    glossary: list[GlossaryPairOut] = Field(default_factory=list)


class SubmissionApproveRequest(BaseModel):
    section_modes: dict[str, str] = Field(default_factory=dict)


def _submission_out(db, row: ChapterSubmission) -> SubmissionOut:
    student = db.get(User, row.student_id)
    return SubmissionOut(
        id=row.id,
        chapter_id=row.chapter_id,
        status=row.status,
        student_name=student.name if student else "",
        question_count=len((row.payload or {}).get("questions") or []),
    )


def _submission_detail(db, row: ChapterSubmission) -> SubmissionDetailOut:
    incoming = ImportRequest(**(row.payload or {}))
    return SubmissionDetailOut(
        **_submission_out(db, row).model_dump(),
        title=incoming.title,
        textbook_text=incoming.textbook_text,
        content_kind=incoming.content_kind,
        questions=incoming.questions,
        curveball=incoming.curveball,
        units=incoming.units,
        glossary=incoming.glossary,
    )


def _own_chapter(db, user: User, chapter_id: str) -> Chapter:
    if user.role != "teacher":
        raise HTTPException(status_code=403, detail="Teacher account required.")
    chapter = access.visible_chapter(db, user, chapter_id)
    if chapter is None:
        raise HTTPException(status_code=404, detail="That chapter does not exist.")
    if chapter.teacher_id != user.id:
        raise HTTPException(
            status_code=403, detail="Only the teacher who added this chapter can review it."
        )
    return chapter


@router.post("/submissions", response_model=SubmissionOut, status_code=201)
def create_submission(
    payload: SubmissionRequest, user: CurrentUser, db: DbSession
) -> SubmissionOut:
    """Queue a student's upload for a published chapter; nothing goes live."""
    chapter = access.visible_chapter(db, user, payload.chapter_id)
    if chapter is None:
        raise HTTPException(status_code=404, detail="That chapter does not exist.")
    if not chapter.teacher_id:
        raise HTTPException(
            status_code=400,
            detail="This chapter has no teacher to review additions. "
            "Choose a chapter your teacher added.",
        )
    # A student never chooses how approval rewrites the chapter: stored
    # modes are discarded here and rebuilt from the teacher's approval.
    payload.payload.section_modes = {}
    _validate_payload(payload.payload)
    row = ChapterSubmission(
        chapter_id=chapter.id,
        student_id=user.id,
        payload=payload.payload.model_dump(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _submission_out(db, row)


@router.get("/chapters/{chapter_id}/submissions", response_model=list[SubmissionOut])
def list_submissions(
    chapter_id: str, user: CurrentUser, db: DbSession
) -> list[SubmissionOut]:
    """Pending and decided student submissions for the chapter's teacher.

    Pending rows are fetched separately (newest 50) so a long run of
    decided submissions can never push an undecided one off the page.
    """
    chapter = _own_chapter(db, user, chapter_id)
    pending = db.scalars(
        select(ChapterSubmission)
        .where(
            ChapterSubmission.chapter_id == chapter.id,
            ChapterSubmission.status == "pending",
        )
        .order_by(ChapterSubmission.created_at.desc())
        .limit(50)
    ).all()
    decided = db.scalars(
        select(ChapterSubmission)
        .where(
            ChapterSubmission.chapter_id == chapter.id,
            ChapterSubmission.status != "pending",
        )
        .order_by(ChapterSubmission.created_at.desc())
        .limit(50)
    ).all()
    return [_submission_out(db, row) for row in [*pending, *decided]]


@router.get(
    "/chapters/{chapter_id}/submissions/{submission_id}",
    response_model=SubmissionDetailOut,
)
def submission_detail(
    chapter_id: str,
    submission_id: str,
    user: CurrentUser,
    db: DbSession,
) -> SubmissionDetailOut:
    """One submission's full content, readable only by the chapter teacher."""
    chapter = _own_chapter(db, user, chapter_id)
    row = db.get(ChapterSubmission, submission_id)
    if row is None or row.chapter_id != chapter.id:
        raise HTTPException(status_code=404, detail="That submission does not exist.")
    return _submission_detail(db, row)


def _claim_submission(db, row: ChapterSubmission, status: str) -> bool:
    """Claim a pending submission with one conditional update.

    Two tabs can both read the row as pending; the conditional update is
    the single decision point, so approval applies its content exactly
    once and a racing rejection cannot flip a published submission.
    """
    claimed = db.execute(
        update(ChapterSubmission)
        .where(
            ChapterSubmission.id == row.id,
            ChapterSubmission.status == "pending",
        )
        .values(status=status)
    )
    if claimed.rowcount != 1:
        return False
    row.status = status
    return True


@router.post(
    "/chapters/{chapter_id}/submissions/{submission_id}/approve",
    response_model=SubmissionOut,
)
def approve_submission(
    chapter_id: str,
    submission_id: str,
    payload: SubmissionApproveRequest,
    user: CurrentUser,
    db: DbSession,
) -> SubmissionOut:
    """Publish a student submission into the chapter with chosen section modes."""
    chapter = _own_chapter(db, user, chapter_id)
    row = db.get(ChapterSubmission, submission_id)
    if row is None or row.chapter_id != chapter.id:
        raise HTTPException(status_code=404, detail="That submission does not exist.")
    if row.status != "pending":
        raise HTTPException(status_code=409, detail="This submission was already decided.")
    incoming = ImportRequest(**(row.payload or {}))
    # Approval modes come only from the teacher's request. Anything stored
    # with the submission (including legacy rows) is discarded first, so a
    # student cannot smuggle destructive choices into the approval.
    incoming.section_modes = payload.section_modes or {}
    modes = _validated_modes(incoming)
    if "textbook" not in (incoming.section_modes or {}):
        # A student's textbook text never silently replaces the chapter's.
        modes["textbook"] = "keep"
    _validate_payload(incoming)
    if not _claim_submission(db, row, "approved"):
        raise HTTPException(status_code=409, detail="This submission was already decided.")
    _apply_textbook_glossary(db, chapter, incoming, modes)
    _import_payload_items(db, chapter, incoming, chapter.language or "en", modes)
    db.commit()
    return _submission_out(db, row)


@router.post(
    "/chapters/{chapter_id}/submissions/{submission_id}/reject",
    response_model=SubmissionOut,
)
def reject_submission(
    chapter_id: str, submission_id: str, user: CurrentUser, db: DbSession
) -> SubmissionOut:
    chapter = _own_chapter(db, user, chapter_id)
    row = db.get(ChapterSubmission, submission_id)
    if row is None or row.chapter_id != chapter.id:
        raise HTTPException(status_code=404, detail="That submission does not exist.")
    if row.status != "pending":
        raise HTTPException(status_code=409, detail="This submission was already decided.")
    if not _claim_submission(db, row, "rejected"):
        raise HTTPException(status_code=409, detail="This submission was already decided.")
    db.commit()
    return _submission_out(db, row)
