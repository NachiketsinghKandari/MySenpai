"""Compatibility shim for `app.tutor.pedagogy.content`."""

from app.tutor.pedagogy.content import (
    chunk_index,
    chunk_labels,
    hint_text,
    model_answer,
    prompt_text,
    spoken_of,
)

__all__ = [
    "chunk_index",
    "chunk_labels",
    "hint_text",
    "model_answer",
    "prompt_text",
    "spoken_of",
]
