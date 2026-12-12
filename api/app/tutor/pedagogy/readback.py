"""Settle one read-along answer for either voice transport.

Read-back is practice, never mastery: prior independent landed/missing
evidence is returned unchanged, newly read points are reported separately
as ``practiced``, and the question is never complete from a read-back.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.tutor.text_utils import normalize

from .grading import answer_matches_question, chunk_labels, matched_labels


@dataclass(frozen=True)
class ReadbackSettlement:
    landed: list[str]
    missing: list[str]
    practiced: list[str] = field(default_factory=list)
    # Kept for existing callers; read-back never lands a point.
    newly_landed: list[str] = field(default_factory=list)
    complete: bool = False


def settle_readback(
    question: Any,
    progress: Any,
    text: str,
    target: str,
) -> ReadbackSettlement:
    """Return prior evidence unchanged, with read-back matches as practiced."""
    labels = chunk_labels(question)
    prior_landed = set(getattr(progress, "landed_labels", None) or [])
    landed = [label for label in labels if label in prior_landed]
    stored_missing = getattr(progress, "missing_labels", None)
    if stored_missing is None:
        missing = [label for label in labels if label not in prior_landed]
    else:
        missing = [label for label in labels if label in set(stored_missing)]
        missing += [label for label in stored_missing if label not in labels]
    covered = set(matched_labels(question.recall_chunks, text))
    if normalize(text) == normalize(target) or answer_matches_question(question, text):
        covered = set(labels)
    practiced = [label for label in labels if label in covered and label not in prior_landed]
    return ReadbackSettlement(
        landed=landed,
        missing=missing,
        practiced=practiced,
        newly_landed=[],
        complete=False,
    )
