"""One typed view of authored question content.

The seed, the tutor, the compiler and the report all need the same answers to
two questions: *what does this question say in this language?* and *what are
this point's own words?* Keeping those answers in one place means a copy or
schema change lands once instead of in five call sites.

Nothing here touches the database or Pipecat. It is a pure read of the fields
already stored on a question, so it can be used from a request, a worker or a
test without a session.
"""

from __future__ import annotations

from typing import Any

from .text import normalize


def _language(language: str | None) -> str:
    return (language or "en").strip().lower()


def prompt_text(question: Any, language: str = "en") -> str:
    """The question in the language the child hears."""
    normalized = _language(language)
    if normalized == "hi" and getattr(question, "prompt_hi", None):
        return str(question.prompt_hi)
    if normalized == "hinglish" and getattr(question, "prompt_hinglish", None):
        return str(question.prompt_hinglish)
    if normalized == "mr" and getattr(question, "prompt_mr", None):
        return str(question.prompt_mr)
    return str(getattr(question, "prompt", "") or "")


def hint_text(question: Any, language: str = "en") -> str:
    """The authored hint in the same language as the question."""
    normalized = _language(language)
    if normalized == "hi" and getattr(question, "hint_hi", None):
        return str(question.hint_hi)
    if normalized == "hinglish" and getattr(question, "hint_hinglish", None):
        return str(question.hint_hinglish)
    if normalized == "mr" and getattr(question, "hint_mr", None):
        return str(question.hint_mr)
    return str(getattr(question, "hint", "") or "")


def chunk_index(question: Any) -> dict[str, dict]:
    """Authored points keyed by label, in the order the child hears them."""
    return {
        str(chunk.get("label", "")).strip(): chunk
        for chunk in (getattr(question, "recall_chunks", None) or [])
        if isinstance(chunk, dict) and str(chunk.get("label", "")).strip()
    }


def chunk_labels(question: Any) -> list[str]:
    """The point labels in authored order, without empty entries."""
    return [
        str(chunk.get("label", "")).strip()
        for chunk in (getattr(question, "recall_chunks", None) or [])
        if isinstance(chunk, dict) and str(chunk.get("label", "")).strip()
    ]


def spoken_of(index: dict[str, dict], label: str) -> str:
    """The point's own words, including its comparison side when it has one.

    A comparison point read without its side is ambiguous: "employ many
    people" could belong to either column, so the correction includes the
    heading the child has to say with it.
    """
    chunk = index.get(label) or {}
    text = str(chunk.get("spoken") or label).strip()
    group = str(chunk.get("group", "") or "").strip()
    if group and normalize(group) not in normalize(text):
        text = f"{group}: {text}"
    return text


def cue_of(index: dict[str, dict], label: str, default_cue: str = "") -> str:
    """The authored cue for a wholly silent child, never a correction.

    A cue that just repeats the term reads as a stutter ("Next: X. X"), so it
    is dropped rather than spoken twice.
    """
    chunk = index.get(label) or {}
    label_text = str(chunk.get("label") or label).strip()
    cue = str(chunk.get("cue") or "").strip()
    if not cue:
        cue = str(default_cue or "").strip() or label_text
    return "" if normalize(cue) == normalize(label_text) else cue


def model_answer(question: Any) -> str:
    """The complete answer the child should be able to say.

    Authored questions carry one written answer. Uploaded chapters sometimes
    do not, so the points themselves become the model. An empty string means
    there is nothing worth revealing.
    """
    answer = str(getattr(question, "expected_answer", "") or "").strip()
    if answer:
        return answer
    index = chunk_index(question)
    points = [spoken_of(index, label) for label in chunk_labels(question)]
    return " ".join(point for point in points if point).strip()


__all__ = [
    "chunk_index",
    "chunk_labels",
    "cue_of",
    "hint_text",
    "model_answer",
    "prompt_text",
    "spoken_of",
]
