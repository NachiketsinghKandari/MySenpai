"""Speak the line for one graded turn, without repeating it.

Grading decides state and credit; it must not turn an on-track stall into
point-feeding.  A graded on-track stall therefore selects the same
continuation span the pause path uses, and spends the shared assistance
budget through ``assistance.emit_assistance``.  A spent budget (or
explicit answer help with no completion plan) enters practice reveal
instead of another assist.
"""

from __future__ import annotations

import inspect
import logging
from types import SimpleNamespace
from typing import Any

from app.tutor.text_utils import normalize

from ..pedagogy.coaching import is_explicit_help
from ..pedagogy.continuation import continuation_span, continuation_wire
from ..pedagogy.grading import is_comparison_question
from . import assistance, reveal_playback

logger = logging.getLogger(__name__)


def _record_coach(tutor: Any, question: Any, reason: str, line: str) -> None:
    tutor._record_coach(question, SimpleNamespace(reason=reason, text=line))


def _reason(result: Any, fallback: str) -> str:
    return str(result.meta.get("coach_reason") or fallback)


async def _play_span(
    tutor: Any, question: Any, span: Any, line: str, heard: str = ""
) -> bool:
    if await tutor._play_continuation_span(question, span, line, heard):
        return True
    wire = continuation_wire(
        question, heard, language=tutor.session.language, span=span
    )
    played = await tutor.speak(
        line,
        echo_reference=False,
        pause_s=0.3,
        **({"continuation": wire} if wire is not None else {}),
    )
    return played is not False


async def _emit_continuation(tutor: Any, question: Any, result: Any, heard: str) -> bool | None:
    """True/False when a span was selected; None when the turn is off-track."""
    if is_comparison_question(question):
        return None
    span = continuation_span(question, heard, language=tutor.session.language)
    if span is None:
        return None
    line = span.text
    if hasattr(tutor, "_said_lines") and normalize(line) in tutor._said_lines:
        logger.info("Graded continuation already said: %r", line[:60])
        # The grading line may carry a different cue (the first missing
        # point) than the already-said span; speak that instead of
        # stranding the turn in silence.
        if normalize(getattr(result, "assistant_text", "")) == normalize(line):
            return False
        return None
    return await assistance.emit_assistance(
        tutor,
        question.id,
        lambda: _play_span(tutor, question, span, line, heard),
        record=lambda: _record_coach(tutor, question, _reason(result, "continuation"), line),
        fingerprint_text=heard,
    )


async def _emit_line(
    tutor: Any, question: Any, result: Any, heard: str, *, repeat_attempt: bool
) -> bool:
    line = result.assistant_text
    if not line:
        return False

    async def play() -> bool:
        # A decision line is re-emitted on each new stall turn: suppressing
        # it as a duplicate would strand the shared budget below the cap.
        played = await tutor.speak(line, echo_reference=False, pause_s=0.3, repeatable=True)
        return played is not False

    return await assistance.emit_assistance(
        tutor,
        question.id,
        play,
        record=lambda: _record_coach(tutor, question, _reason(result, "graded"), line),
        fingerprint_text=heard,
    )


async def speak_graded_line(
    tutor: Any,
    question: Any,
    result: Any,
    heard: str,
    *,
    repeat_attempt: bool,
) -> bool:
    """Speak ``result``'s line and return whether the child heard anything."""
    if getattr(result, "completion", None) is not None:
        deliver = getattr(tutor, "_deliver_completion", None)
        current = tutor._current() if callable(getattr(tutor, "_current", None)) else None
        if callable(deliver) and current:
            return await deliver(question, current[1], result)
        return False

    if result.complete or result.advance:
        # A terminal verdict with no completion plan (legacy close paths in
        # the caller).  Uncounted, as before.
        played = await tutor.speak(
            result.assistant_text, echo_reference=False, repeatable=repeat_attempt
        )
        return played is not False

    if assistance.spent(tutor, question.id) or (
        is_explicit_help(heard) and not getattr(result, "completion", None)
    ):
        # No further assist may play (or explicit answer help arrived with
        # no plan): terminal practice, never a bare point.
        logger.info("Entering practice reveal for question=%s", question.id)
        return await reveal_playback.enter_practice(tutor, question)

    coach_reason = (getattr(result, "meta", None) or {}).get("coach_reason")
    correction = bool(
        getattr(result, "trap", None)
        or getattr(result, "pending_label", None)
        or coach_reason in {"correct_in_place", "super_wrong"}
    )
    if correction:
        return await _emit_line(
            tutor, question, result, heard, repeat_attempt=repeat_attempt
        )

    maybe_slot = getattr(tutor, "_maybe_fire_slot_correction", None)
    if callable(maybe_slot) and not correction:
        fired = maybe_slot(heard, source="graded")
        if inspect.isawaitable(fired):
            fired = await fired
        if fired:
            return True

    continued = await _emit_continuation(tutor, question, result, heard)
    if continued is not None:
        # A selected span either played or was suppressed; never fall
        # through to speaking the grading line as a bare point.
        return continued
    return await _emit_line(tutor, question, result, heard, repeat_attempt=repeat_attempt)


__all__ = ["speak_graded_line"]
