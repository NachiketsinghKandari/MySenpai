"""Apply an import payload to a chapter (new or existing), per section."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import HTTPException
from sqlalchemy import func, select

from ..api_schemas import ComparisonOut
from ..database_models import Chapter, Question
from ..tutor.text_utils import normalize
from .ingestion import Comparison, parse_comparison
from .question_write import apply_question_content, chunk_for
from .unit_import import import_recitation_unit

if TYPE_CHECKING:
    from ..routers.materials import ImportRequest, QuestionIn

_SECTION_MODES = {"append", "replace", "keep"}

def _comparison_in(comparison: ComparisonOut | None) -> Comparison | None:
    if comparison is None:
        return None
    return parse_comparison(comparison.model_dump())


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
    if q_in.kind in ("cloze", "transform", "recite", "speech"):
        question.kind = q_in.kind
    return question


def _validated_modes(payload: ImportRequest) -> dict[str, str]:
    """Resolve per-section append/replace/keep choices with safe defaults."""
    modes = {
        "textbook": "replace",
        "questions": "append",
        "glossary": "append",
        "units": "append",
        "curveball": "append",
    }
    for section, mode in (payload.section_modes or {}).items():
        if section not in modes or mode not in _SECTION_MODES:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown section mode for '{section}': '{mode}'.",
            )
        modes[section] = mode
    return modes


def _validate_payload(payload: ImportRequest) -> None:
    for index, question in enumerate(payload.questions, start=1):
        _validate_import_question(question, index)
    for index, question in enumerate(payload.curveball, start=1):
        _validate_import_question(question, index)
    if payload.content_kind and payload.content_kind not in ("prose", "poem"):
        raise HTTPException(status_code=400, detail="Content kind must be prose or poem.")


def _delete_questions_of_kinds(db, chapter_id: str, kinds: set[str]) -> None:
    if not kinds:
        return
    rows = db.scalars(
        select(Question).where(
            Question.chapter_id == chapter_id, Question.kind.in_(kinds)
        )
    ).all()
    for row in rows:
        db.delete(row)
    if rows:
        db.flush()


def _next_number(db, chapter_id: str) -> int:
    last = db.scalar(
        select(func.max(Question.number)).where(Question.chapter_id == chapter_id)
    )
    return int(last or 0) + 1


def _apply_textbook_glossary(db, chapter: Chapter, payload: ImportRequest, modes) -> None:
    """Apply the textbook/glossary section choices to an existing chapter."""
    incoming = payload.textbook_text.strip()
    if modes["textbook"] == "replace" and incoming:
        chapter.textbook_text = incoming
    elif modes["textbook"] == "append" and incoming:
        existing_text = (chapter.textbook_text or "").strip()
        chapter.textbook_text = f"{existing_text}\n\n{incoming}".strip() if existing_text else incoming
    if payload.content_kind and modes["textbook"] != "keep":
        chapter.content_kind = payload.content_kind
    pairs = [
        {"word": pair.word.strip(), "meaning": pair.meaning.strip()}
        for pair in payload.glossary
        if pair.word.strip() and pair.meaning.strip()
    ]
    if modes["glossary"] == "replace":
        chapter.glossary = pairs
    elif modes["glossary"] == "append" and pairs:
        existing = [p for p in (chapter.glossary or []) if isinstance(p, dict)]
        seen = {normalize(str(p.get("word") or "")) for p in existing}
        merged = list(existing)
        for pair in pairs:
            if normalize(pair["word"]) not in seen:
                seen.add(normalize(pair["word"]))
                merged.append(pair)
        chapter.glossary = merged[:600]


def _import_payload_items(db, chapter: Chapter, payload: ImportRequest, language: str, modes):
    """Import questions/curveball/units honouring per-section modes.

    Returns (created questions, question count, unit count, curveball count).
    """
    created: list[Question] = []
    if modes["questions"] == "replace":
        _delete_questions_of_kinds(
            db, chapter.id, {(q.kind or "recall") for q in payload.questions}
        )
    if modes["units"] == "replace":
        _delete_questions_of_kinds(db, chapter.id, {"recite"})
    if modes["curveball"] == "replace":
        _delete_questions_of_kinds(db, chapter.id, {"recite", "cloze"})
    question_count = 0
    if modes["questions"] != "keep":
        for q_in in payload.questions:
            created.append(_import_question(db, chapter, q_in, language, _next_number(db, chapter.id)))
            question_count += 1
    curveball_count = 0
    if modes["curveball"] != "keep":
        for q_in in payload.curveball:
            created.append(_import_question(db, chapter, q_in, language, _next_number(db, chapter.id)))
            curveball_count += 1
    unit_count = 0
    if modes["units"] != "keep":
        for unit in payload.units:
            unit_count += import_recitation_unit(
                db, chapter, unit, language, _next_number(db, chapter.id)
            )
    return created, question_count, unit_count, curveball_count
