"""Subject style overlays for material extraction.

Each overlay is style guidance only: it tells the extractor which printed
facts to name as key points and to keep verbatim. It never overrides the
core extraction rules, which require copying the material exactly. The
framing in ``extract_system_for`` states that precedence explicitly.
"""

from __future__ import annotations

SUBJECT_OVERLAYS: dict[str, str] = {
    "ENG": "For English: choose key_points that name a story's events, a character's motive or action, or a quoted phrase, and keep any quoted text in the answer word for word.",
    "HIN": "For Hindi: choose key_points that name a story's events, a character's motive or action, or a quoted phrase, and keep any quoted text in the answer word for word.",
    "MAR": "For Marathi: choose key_points that name a story's events, a character's motive or action, or a quoted phrase, and keep any quoted text in the answer word for word.",
    "MAT": "For mathematics: choose key_points that state each definition, formula or step in order, and keep every symbol, number and unit in the answer exactly as printed.",
    "SCI": "For science: choose key_points that state each process step, cause and effect, or condition in order, and keep every number, unit and technical term in the answer exactly as printed.",
    "SST": "For social science: choose key_points that name each event, date, place or person in order, and keep every date, place name and term in the answer exactly as printed.",
    "CIT": "For computer science: choose key_points that state each concept, component or step in order, and keep every technical term, symbol and number in the answer exactly as printed.",
}


def subject_overlay(code: str | None) -> str:
    """The style overlay for a subject code, or "" when there is none.

    Per-grade seeded subjects suffix the grade onto the base code (``SCI9``
    for Class 9 Science; Class 7 keeps the bare ``SCI``), so trailing digits
    are stripped before lookup.
    """
    base = (code or "").strip().upper().rstrip("0123456789")
    return SUBJECT_OVERLAYS.get(base, "")


__all__ = ["SUBJECT_OVERLAYS", "subject_overlay"]
