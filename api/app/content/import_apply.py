"""Apply an import payload to a chapter (new or existing), per section."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import HTTPException
from sqlalchemy import delete, func, select, update

from ..api_schemas import ComparisonOut
from ..database_models import (
    Chapter,
    LearningSession,
    Observation,
    Question,
    QuestionProgress,
    SessionAudio,
    Turn,
    utcnow,
)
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
    db, chapter: Chapter, q_in: QuestionIn, language: str, number: int, section: str = "questions"
) -> Question:
    question = Question(chapter_id=chapter.id, number=number, origin="upload")
    db.add(question)
    kind = (q_in.kind or "recall").strip().lower()
    # Cloze alternatives are spellings of the one tested word: a single chunk
    # whose accepts list the printed options, not separate required points.
    recall_chunks = None
    if kind == "cloze" and q_in.accepts:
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
    if kind in ("cloze", "transform", "recite", "speech"):
        question.kind = kind
    question.section = section
    return question


def _validated_modes(payload: ImportRequest) -> dict[str, str]:
    """Resolve per-section append/replace/keep choices with safe defaults."""
    modes = {
        "textbook": "keep",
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
    # A section-only upload may carry no ordinary questions, but it must
    # still carry something: textbook, glossary, units, or curveball.
    has_content = bool(
        payload.questions
        or payload.curveball
        or payload.units
        or payload.glossary
        or payload.textbook_text.strip()
    )
    if not has_content:
        raise HTTPException(
            status_code=400,
            detail="Add at least one question, textbook text, word meanings, "
            "recitation, or curveball item before saving.",
        )
    for index, question in enumerate(payload.questions, start=1):
        _validate_import_question(question, index)
    for index, question in enumerate(payload.curveball, start=1):
        _validate_import_question(question, index)
    if payload.content_kind and payload.content_kind not in ("prose", "poem"):
        raise HTTPException(status_code=400, detail="Content kind must be prose or poem.")


_QUESTION_SECTIONS = {"questions", "units", "curveball", "speech"}


def _question_section(question: Question) -> str:
    """The section that owns a row; legacy rows derive it from kind+prompt.

    Recitation units carry kind=recite with a "Recite ..." prompt, curveball
    twists are also kind=recite, and ordinary questions and curveball share
    kind=cloze, so kind alone cannot separate the sections replace acts on.
    """
    stored = (question.section or "").strip().lower()
    if stored in _QUESTION_SECTIONS:
        return stored
    kind = (question.kind or "").strip().lower()
    if kind == "speech":
        return "speech"
    if kind == "recite":
        prompt = (question.prompt or "").strip().lower()
        return "units" if prompt.startswith("recite ") else "curveball"
    return "questions"


def _stop_and_remap_active_sessions(db, rows: list[Question]) -> None:
    """Safely stop live lessons on a chapter that is losing questions.

    A connected tutor holds its question list in memory, so deleting under
    it would strand buffered writes, ask deleted questions, and leave a
    stale current index that skips questions on reconnect. Every active
    session on the chapter is therefore completed and its index remapped
    to the next surviving question; the student's next lesson starts
    fresh on the updated list.
    """
    doomed_by_chapter: dict[str, set[str]] = {}
    for row in rows:
        doomed_by_chapter.setdefault(row.chapter_id, set()).add(row.id)
    for chapter_id, doomed in doomed_by_chapter.items():
        ordered = [
            question.id
            for question in db.scalars(
                select(Question)
                .where(Question.chapter_id == chapter_id)
                .order_by(Question.number)
            ).all()
        ]
        if not ordered:
            continue
        survivors = [qid for qid in ordered if qid not in doomed]
        sessions = db.scalars(
            select(LearningSession).where(
                LearningSession.chapter_id == chapter_id,
                LearningSession.status == "active",
            )
        ).all()
        for session in sessions:
            index = min(max(session.current_question_index, 0), len(ordered) - 1)
            session.current_question_index = next(
                (
                    survivors.index(qid)
                    for qid in ordered[index:]
                    if qid in survivors
                ),
                max(0, len(survivors) - 1),
            )
            session.status = "completed"
            session.completed_at = utcnow()


def delete_question_rows(db, rows: list[Question]) -> None:
    """Remove questions together with their per-question practice state.

    Progress rows are meaningless without their question; transcript,
    observation and audio rows keep their content with question_id cleared,
    so a practised question can be removed without breaking (or silently
    erasing) the sessions that practised it. Live lessons on the removed
    questions are stopped and remapped first (see above).
    """
    if not rows:
        return
    _stop_and_remap_active_sessions(db, rows)
    ids = [row.id for row in rows]
    db.execute(
        delete(QuestionProgress).where(QuestionProgress.question_id.in_(ids))
    )
    for model in (Turn, Observation, SessionAudio):
        db.execute(
            update(model)
            .where(model.question_id.in_(ids))
            .values(question_id=None)
        )
    for row in rows:
        db.delete(row)
    db.flush()


def _delete_section_questions(db, chapter_id: str, section: str) -> None:
    rows = [
        question
        for question in db.scalars(
            select(Question).where(Question.chapter_id == chapter_id)
        ).all()
        if _question_section(question) == section
    ]
    delete_question_rows(db, rows)


def _renumber_chapter_questions(db, chapter_id: str) -> None:
    rows = db.scalars(
        select(Question)
        .where(Question.chapter_id == chapter_id)
        .order_by(Question.number)
    ).all()
    changed = False
    for number, row in enumerate(rows, start=1):
        if row.number != number:
            row.number = number
            changed = True
    if changed:
        # Callers read max(number) next; with autoflush off the renumbered
        # values must reach the database first or the next insert reopens
        # the gap this renumber just closed.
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
    replaced = False
    for section in ("questions", "units", "curveball"):
        if modes[section] == "replace":
            _delete_section_questions(db, chapter.id, section)
            replaced = True
    if replaced:
        _renumber_chapter_questions(db, chapter.id)
    question_count = 0
    if modes["questions"] != "keep":
        for q_in in payload.questions:
            created.append(_import_question(db, chapter, q_in, language, _next_number(db, chapter.id), section="questions"))
            question_count += 1
    curveball_count = 0
    if modes["curveball"] != "keep":
        for q_in in payload.curveball:
            created.append(_import_question(db, chapter, q_in, language, _next_number(db, chapter.id), section="curveball"))
            curveball_count += 1
    unit_count = 0
    if modes["units"] != "keep":
        for unit in payload.units:
            unit_count += import_recitation_unit(
                db, chapter, unit, language, _next_number(db, chapter.id)
            )
    return created, question_count, unit_count, curveball_count
