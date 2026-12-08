"""What happens when a question is finished.

Pure policy: decide whether the tutor models the full answer and whether the
child repeats it. The executor speaks the plan; this module owns no transport.

Coverage is measured on the authored key points, not raw words. A point is one
thing the child had to say, so a short fluent answer is not punished for being
shorter than the model sentence. More than half the points missing is the
read-along case; at exactly half the child keeps the answer and moves on.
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


def _missing_labels(
    labels: list[str],
    *,
    states: dict[str, str] | None,
    missing: list[str] | None,
) -> tuple[str, ...]:
    """Which authored points are still unanswered.

    A caller that knows the graded missing list wins over the state map. An
    absent state map is not the same as "everything missing": tests and the
    follow-up close use it to mean "no per-point information", so the
    correction tries are the only signal.
    """
    if missing is not None:
        wanted = set(missing)
        return tuple(label for label in labels if label in wanted)
    if states:
        return tuple(label for label in labels if _state(states, label) != "correct")
    return ()


def plan_completion(
    question: Any,
    *,
    states: dict[str, str] | None = None,
    correction_tries: dict[str, int] | None = None,
    missing: list[str] | None = None,
) -> CompletionPlan | None:
    """Model the full answer, and ask for a repeat only when most is missing.

    Three end states:

    - ``clean``: every point landed first time. The next question follows;
      neither the full answer nor a fixed praise line is replayed.
    - ``answer``: a small gap, or a point that needed correction. Tara says
      the full answer once, without a read-along, and the next question
      follows.
    - ``practice``: more than half the points are missing. Tara says the full
      answer and the child reads it back.
    """
    answer = model_answer(question)
    labels = chunk_labels(question)
    if not answer:
        return None
    absent = _missing_labels(labels, states=states, missing=missing)
    missing_share = len(absent) / len(labels) if labels else 0.0
    corrected = (
        correction_load(labels, states=states, correction_tries=correction_tries)
        > 0.0
    )
    if missing_share > 0.5:
        reason = "practice"
    elif absent or corrected:
        reason = "answer"
    else:
        reason = "clean"
    return CompletionPlan(
        answer=answer,
        ask_repeat=reason == "practice",
        reason=reason,
        missing=absent,
    )


__all__ = ["CompletionPlan", "correction_load", "plan_completion"]
