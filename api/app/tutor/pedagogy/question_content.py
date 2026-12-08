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

from ..language.registry import hint_text, prompt_text
from app.tutor.text_utils import normalize

# `prompt_text` and `hint_text` live with the language profile; re-exported
# here because question content is the tutor's one typed view of a question.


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
    "hint_text",
    "model_answer",
    "prompt_text",
    "spoken_of",
]
