"""What happens when a question is finished.

Pure policy: decide whether the tutor models the full answer and whether the
child repeats it. The executor speaks the plan; this module owns no transport.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .question_content import chunk_labels, model_answer


@dataclass(slots=True)
class CompletionPlan:
    """The end-of-question instruction the executor follows."""

    answer: str
    ask_repeat: bool = False
    reason: str = "clean"
    # Missing points, in authored order, for the practice line.
    missing: tuple[str, ...] = ()


def _state(states: dict[str, str] | None, label: str) -> str:
    return str((states or {}).get(label) or "missing")


def _tries(tries: dict[str, int] | None, label: str) -> int:
    try:
        return max(0, int((tries or {}).get(label, 0)))
    except (TypeError, ValueError):
        return 0


def correction_load(
    labels: list[str],
    *,
    states: dict[str, str] | None = None,
    correction_tries: dict[str, int] | None = None,
) -> float:
    """How much of the answer needed correction, between 0 and 1.

    A point counts as corrected when it did not arrive correct or when the
    tutor had to ask for its exact words.
    """
    if not labels:
        return 0.0
    if not states:
        corrected = sum(1 for label in labels if _tries(correction_tries, label) > 0)
    else:
        corrected = sum(
            1
            for label in labels
            if _state(states, label) != "correct"
            or _tries(correction_tries, label) > 0
        )
    return corrected / len(labels)


def plan_completion(
    question: Any,
    *,
    states: dict[str, str] | None = None,
    correction_tries: dict[str, int] | None = None,
    missing: list[str] | None = None,
    attempts: int = 0,
    force_repeat: bool = False,
) -> CompletionPlan | None:
    """Model the full answer, and repeat it when the answer was shaky.

    A capped answer always repeats. ``attempts`` catches a child who needed
    several turns to assemble points that were never marked wrong.
    """
    answer = model_answer(question)
    labels = chunk_labels(question)
    missing_labels = tuple(label for label in labels if label in set(missing or []))
    if not answer:
        return None
    load = correction_load(
        labels,
        states=states,
        correction_tries=correction_tries,
    )
    struggled = attempts > max(2, len(labels) // 2)
    shaky = load > 0.5 or struggled
    return CompletionPlan(
        answer=answer,
        ask_repeat=bool(force_repeat or shaky),
        reason="practice" if force_repeat else ("shaky" if shaky else "clean"),
        missing=missing_labels,
    )


__all__ = ["CompletionPlan", "correction_load", "plan_completion"]
