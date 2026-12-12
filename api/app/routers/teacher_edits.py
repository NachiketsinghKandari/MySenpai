"""Teacher edit-by-instruction: propose a change, then apply it audited.

Proposing writes nothing: it reads the saved question, asks the model for the
changed fields only, and checks every proposed answer sentence against the
saved answer. Applying is a separate endpoint that revalidates everything,
refuses a stale base, requires an explicit override for new wording, writes
through the one content funnel, and records a QuestionEdit audit row.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session

from ..api_schemas import (
    ApplyEditByInstructionRequest,
    EditByInstructionProposalOut,
    EditByInstructionRequest,
    TeacherChapterQuestion,
    TeacherQuestionUpdate,
)
from ..content.edit_instruction import (
    EditUnavailable,
    EditUnusable,
    content_snapshot,
    propose_edit,
    snapshot_fingerprint,
    unsupported_sentences,
    validate_proposal,
)
from ..content.question_write import apply_question_content
from ..database_models import Chapter, Question, QuestionEdit, User
from ..dependencies import CurrentUser, DbSession
from ..settings import get_settings
from .teacher import _chapter_question_out, _editable_chapter, _require_teacher

router = APIRouter(prefix="/api/teacher", tags=["teacher"])

_UNAVAILABLE_DETAIL = (
    "Suggest an edit is not available right now. Type the change yourself instead."
)
_UNUSABLE_DETAIL = (
    "The suggestion did not come back in a usable form. "
    "Try again, or type the change yourself."
)


def _gate(
    db: Session, user: User, chapter_id: str, question_id: str
) -> tuple[Chapter, Question]:
    _require_teacher(user)
    chapter = _editable_chapter(db, user, chapter_id)
    question = db.get(Question, question_id)
    if not question or question.chapter_id != chapter.id:
        raise HTTPException(status_code=404, detail="Question not found.")
    return chapter, question


def _check_fingerprint(before: dict, expected: str) -> None:
    if snapshot_fingerprint(before) != expected:
        raise HTTPException(
            status_code=409,
            detail=(
                "This question changed since the suggestion was made. "
                "Ask for a new suggestion."
            ),
        )


@router.post(
    "/chapters/{chapter_id}/questions/{question_id}/edit-by-instruction",
    response_model=EditByInstructionProposalOut,
)
async def propose_edit_by_instruction(
    chapter_id: str,
    question_id: str,
    payload: EditByInstructionRequest,
    user: CurrentUser,
    db: DbSession,
) -> EditByInstructionProposalOut:
    """Write a suggestion from an instruction. Never writes to the database."""
    chapter, question = _gate(db, user, chapter_id, question_id)
    instruction = payload.instruction.strip()
    if not instruction:
        raise HTTPException(status_code=400, detail="Write what to change.")
    settings = get_settings()
    if not settings.edit_by_instruction_enabled:
        raise HTTPException(status_code=503, detail=_UNAVAILABLE_DETAIL)
    snapshot = content_snapshot(question)
    traps_present = bool(question.traps)
    follow_up_present = bool(question.follow_up)
    language = chapter.language or "en"
    # Release the transaction (and any Turso stream) before the model call.
    db.rollback()
    try:
        result = await propose_edit(
            snapshot,
            traps_present=traps_present,
            follow_up_present=follow_up_present,
            instruction=instruction,
            language=language,
            settings=settings,
        )
    except EditUnavailable as exc:
        raise HTTPException(status_code=503, detail=_UNAVAILABLE_DETAIL) from exc
    except EditUnusable as exc:
        raise HTTPException(status_code=502, detail=_UNUSABLE_DETAIL) from exc
    return EditByInstructionProposalOut(
        proposal=TeacherQuestionUpdate(**result.proposal),
        override_required=result.override_required,
        unsupported_sentences=result.unsupported_sentences,
        base_fingerprint=snapshot_fingerprint(snapshot),
        would_clear_traps=result.would_clear_traps,
    )


@router.post(
    "/chapters/{chapter_id}/questions/{question_id}/apply",
    response_model=TeacherChapterQuestion,
)
def apply_edit_by_instruction(
    chapter_id: str,
    question_id: str,
    payload: ApplyEditByInstructionRequest,
    user: CurrentUser,
    db: DbSession,
) -> TeacherChapterQuestion:
    """Apply a proposal the teacher reviewed, and audit it."""
    chapter, question = _gate(db, user, chapter_id, question_id)
    before = content_snapshot(question)
    _check_fingerprint(before, payload.base_fingerprint)
    try:
        prompt, answer, key_points, comparison = validate_proposal(
            payload.proposal.model_dump()
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    unsupported = unsupported_sentences(answer, question.expected_answer or "")
    server_override = bool(unsupported)
    if unsupported and not payload.answer_override:
        raise HTTPException(
            status_code=409,
            detail="This suggestion adds new wording that is not in the saved answer.",
        )
    try:
        apply_question_content(
            db,
            question,
            chapter_language=chapter.language or "en",
            prompt=prompt,
            answer=answer,
            key_points=key_points,
            comparison=comparison,
            required_words_extras=None,
            origin="teacher",
            content_version=0,
        )
        after = content_snapshot(question)
        db.add(
            QuestionEdit(
                question_id=question.id,
                teacher_id=user.id,
                instruction=payload.instruction.strip(),
                input_kind=payload.input_kind,
                override=server_override,
                override_claimed=payload.answer_override,
                before=before,
                after=after,
            )
        )
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _chapter_question_out(question)
