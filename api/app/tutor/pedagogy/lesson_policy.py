"""What happens when a question is finished.

Pure policy: decide whether the tutor shows the full answer once or
models it for practice. The executor speaks the plan; this module owns
no transport.

Two outcomes only. ``clean=True`` is a guided success within budget:
show the answer once and advance. Anything else (budget spent,
explicit help, corrections exhausted) is practice: say the answer and
read it back.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .question_content import chunk_labels, model_answer


@dataclass(slots=True)
class CompletionPlan:
    """The end-of-question instruction the executor follows."""

    answer: str
    reason: str = "practice"
    # Missing points, in authored order, for the practice line.
    missing: tuple[str, ...] = ()


def _state(states: dict[str, str] | None, label: str) -> str:
    return str((states or {}).get(label) or "missing")


def _missing_labels(
    labels: list[str],
    *,
    states: dict[str, str] | None,
    missing: list[str] | None,
) -> tuple[str, ...]:
    """Which authored points are still unanswered.

    A caller that knows the graded missing list wins over the state map. An
    absent state map means "no per-point information", so nothing is
    reported missing.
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
    missing: list[str] | None = None,
    clean: bool = False,
) -> CompletionPlan | None:
    """Show the answer once on success, or model it for practice.

    ``clean=True`` (success within budget) shows the answer without a
    read-back. The default is practice: reveal with read-back.
    """
    answer = model_answer(question)
    if not answer:
        return None
    labels = chunk_labels(question)
    return CompletionPlan(
        answer=answer,
        reason="complete" if clean else "practice",
        missing=_missing_labels(labels, states=states, missing=missing),
    )


__all__ = ["CompletionPlan", "plan_completion"]
