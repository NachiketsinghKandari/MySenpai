"""Settle one read-along answer for either voice transport.

The Pipecat tutor and the browser socket receive the same confirmed text but
close the question with different persistence. This module owns the shared
decision: which points are now covered, which are still missing, and whether
the question is complete. Persistence stays with each transport.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .grading import answer_matches_question, chunk_labels, matched_labels
from app.tutor.text_utils import normalize


@dataclass(frozen=True)
class ReadbackSettlement:
    landed: list[str]
    missing: list[str]
    newly_landed: list[str]
    complete: bool


def settle_readback(
    question: Any,
    progress: Any,
    text: str,
    target: str,
) -> ReadbackSettlement:
    """Apply a read-along transcript to the question's progress.

    An exact repeat of the model answer, or a text the grader already accepts
    as a full answer, covers every point. Otherwise the normal point matcher
    decides. Points landed on an earlier attempt stay landed.
    """
    labels = chunk_labels(question)
    covered = set(matched_labels(question.recall_chunks, text))
    if normalize(text) == normalize(target) or answer_matches_question(question, text):
        covered = set(labels)
    previous = set(progress.landed_labels or [])
    merged = previous | covered
    landed = [label for label in labels if label in merged]
    missing = [label for label in labels if label not in landed]
    return ReadbackSettlement(
        landed=landed,
        missing=missing,
        newly_landed=[label for label in landed if label not in previous],
        complete=not missing,
    )
