"""Import recitation units (stanzas/paragraphs) as kind=recite questions."""

from __future__ import annotations

from fastapi import HTTPException

from ..api_schemas import RecitationUnitOut
from ..database_models import Chapter, Question
from ..tutor.text_utils import normalize
from .question_write import apply_question_content


def _line_segments(line: str) -> list[str]:
    """Word-boundary pieces of one recitation line, within chunk limits."""
    segments: list[str] = []
    current = ""
    for word in line.split():
        trial = f"{current} {word}".strip()
        if len(trial) > 140 and current:
            segments.append(current)
            current = word
        else:
            current = trial
    if current:
        segments.append(current)
    return segments


def _unit_parts(lines: list[str]) -> list[tuple[list[str], list[str]]]:
    """Group lines into parts of at most eight unique grading segments.

    Repeated lines (refrains) stay in the answer text but enter grading
    points only once per part, so duplicate-point validation cannot reject
    a stanza. Every line lands in exactly one part, in order.
    """
    parts: list[tuple[list[str], list[str]]] = []
    part_lines: list[str] = []
    part_points: list[str] = []
    part_chars = 0
    seen: set[str] = set()
    for line in lines:
        fresh = [
            segment
            for segment in dict.fromkeys(_line_segments(line))
            if normalize(segment) not in seen
        ]
        if part_lines and (
            len(part_points) + len(fresh) > 8 or part_chars + len(line) > 7000
        ):
            parts.append((part_lines, part_points))
            part_lines, part_points, part_chars, seen = [], [], 0, set()
            fresh = list(dict.fromkeys(_line_segments(line)))
        part_lines.append(line)
        part_chars += len(line) + 1
        for segment in fresh:
            seen.add(normalize(segment))
            part_points.append(segment)
    if part_lines:
        parts.append((part_lines, part_points))
    return parts


def import_recitation_unit(
    db, chapter: Chapter, unit: RecitationUnitOut, language: str, first_number: int
) -> int:
    """Create recitation question(s) (kind=recite) covering one whole unit.

    Returns how many questions were created. Long units split into parts so
    no answer text is truncated to fit short-point limits.
    """
    lines = [line.strip() for line in unit.lines if line.strip()]
    label = unit.label.strip().lower()
    if not lines or not label:
        return 0
    parts = _unit_parts(lines)
    for offset, (part_lines, part_points) in enumerate(parts):
        question = Question(
            chapter_id=chapter.id, number=first_number + offset, origin="upload"
        )
        db.add(question)
        prompt = f"Recite {label}" if len(parts) == 1 else f"Recite {label} part {offset + 1}"
        try:
            apply_question_content(
                db,
                question,
                chapter_language=language,
                prompt=prompt,
                answer="\n".join(part_lines)[:8000],
                key_points=part_points[:8] or ["\n".join(part_lines)[:120]],
                comparison=None,
                required_words_extras=[],
                traps=[],
                follow_up=None,
                variants={},
                origin="upload",
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        question.kind = "recite"
    return len(parts)
