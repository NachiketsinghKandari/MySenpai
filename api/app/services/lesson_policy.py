"""What happens when a question is finished.

The tutor used to close a question the moment every point landed and jump to
the next prompt. That skipped the model answer, which is the part a child needs
to hear after building it themselves. This module decides whether a finished
question gets a full-answer read-back, and whether the child is asked to say it
once more.

It is deliberately pure: no database, no Pipecat, no clock. The tutor turns the
plan into speech and events, so the policy can change without touching the
pipeline, and the legacy runner can use the same plan.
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
    # The points the child has not said yet, in authored order. The executor
    # uses this for the "practise this" line after a capped repeat.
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

    A point counts as corrected when it was not correct on arrival or when the
    tutor had to ask for its exact words. The final state alone is misleading:
    a child who eventually says every point looks perfect, even after six
    corrections. The per-point try counter is the durable memory of that work.
    """
    if not labels:
        return 0.0
    if not states:
        # No state map means the caller has no evidence of a wrong point; only
        # the correction counters can make the answer shaky.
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
    """The full answer to model, and whether to ask for one repeat.

    A clean answer gets the read-back and then moves on. An answer where more
    than half the points needed correction gets the read-back and one spoken
    repeat. A capped answer gets the read-back and the repeat regardless: the
    child was not able to finish it, so hearing it once and saying it once is
    the minimum before the lesson moves on.

    ``attempts`` is the other half of the struggle signal. A point that was
    simply missing is modelled by the ladder, not counted in
    ``correction_tries``; a child who needed several turns to assemble six
    points still needs the repeat.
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
