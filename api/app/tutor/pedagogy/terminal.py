"""Terminal rung when the one remaining point's sentence is the whole answer.

A single-sentence answer has no smaller sentence to model: the point's "model
sentence" is the full answer. Saying that line is therefore the terminal rung,
not a nudge. Marking it here lets the caller reveal the answer and close the
question instead of speaking the full answer without ever advancing, which
otherwise leaves the next identical line to be dropped as a duplicate.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.tutor.text_utils import normalize

from .coaching import CoachDecision, decide
from .question_content import model_answer


def decide_with_terminal(
    question: Any, *, states: dict[str, str] | None = None, **kwargs: Any
) -> CoachDecision:
    """``decide`` plus the single-sentence terminal rule.

    A point already marked wrong has spent its correction budget; the turn is
    closing for practice, not revealing the answer, so the rule stays out.
    """
    decision = decide(question, **kwargs)
    missing = kwargs.get("missing") or []
    if (
        not decision.advance
        and len(missing) == 1
        and not any(state == "wrong" for state in (states or {}).values())
        and kwargs.get("repeated") is None
        and decision.text
        and normalize(decision.text) == normalize(model_answer(question))
    ):
        return replace(
            decision,
            step=max(1, decision.step),
            reason="capped",
            advance=True,
        )
    return decision
