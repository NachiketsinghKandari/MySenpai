"""Shared assistance accounting for one question.

Every form of help the tutor spends on a question — pause continuation,
graded correction, silence nudge, comparison correction —
goes through :func:`emit_assistance`.  The check-and-emit is serialized on
one lock so a pause task and an idle task cannot spend the same final slot
concurrently, and the count (``coach_step``) moves only after playback was
actually emitted.  The budget lives in ``pedagogy.mastery``; the fallback
keeps this module importable while that module is being built.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.tutor.text_utils import normalize

try:  # Owned by the pedagogy workstream; literal until it lands.
    from ..pedagogy.mastery import ASSISTANCE_BUDGET
except ImportError:  # pragma: no cover - replaced by the real constant
    ASSISTANCE_BUDGET = 3

logger = logging.getLogger(__name__)


def _steps(tutor: Any) -> dict[str, int]:
    steps = getattr(tutor, "_coach_steps", None)
    if steps is None:
        steps = {}
        tutor._coach_steps = steps
    return steps


def used(tutor: Any, question_id: str) -> int:
    """Assists successfully emitted for ``question_id`` so far."""
    return int(_steps(tutor).get(question_id, 0))


def spent(tutor: Any, question_id: str) -> bool:
    """True when the shared budget is gone; check before selecting help."""
    return used(tutor, question_id) >= ASSISTANCE_BUDGET


def _assist_lock(tutor: Any) -> asyncio.Lock:
    lock = getattr(tutor, "_assist_lock", None)
    if lock is None:
        lock = asyncio.Lock()
        tutor._assist_lock = lock
    return lock


def child_epoch(tutor: Any) -> int:
    return int(getattr(tutor, "_child_speech_epoch", 0) or 0)


def bump_child_epoch(tutor: Any) -> int:
    """Mark genuinely new child speech (a VAD start or a typed answer)."""
    epoch = child_epoch(tutor) + 1
    tutor._child_speech_epoch = epoch
    return epoch


def remember_assisted_buffer(tutor: Any, text: str, question_id: str) -> None:
    """Fingerprint the buffer an emitted assist was answering."""
    tutor._buffer_fingerprint = (normalize(text), question_id, child_epoch(tutor))


def clear_assisted_buffer(tutor: Any) -> None:
    tutor._buffer_fingerprint = None


def is_unchanged_buffer(tutor: Any, text: str, question_id: str | None = None) -> bool:
    """True when a deadline sees the exact buffer an assist already answered.

    Same normalized text in the same child-speech epoch must not be graded
    again or continue again.  A new epoch (deliberate repeat) or revised
    text is a new turn.
    """
    fingerprint = getattr(tutor, "_buffer_fingerprint", None)
    if not fingerprint:
        return False
    seen_text, seen_question, seen_epoch = fingerprint
    if question_id is not None and seen_question != question_id:
        return False
    return seen_text == normalize(text) and seen_epoch == child_epoch(tutor)


async def emit_assistance(
    tutor: Any,
    question_id: str,
    play: Callable[[], Awaitable[Any]],
    *,
    record: Callable[[], Any] | None = None,
    fingerprint_text: str | None = None,
) -> bool:
    """Serialize check-and-emit for one assistance action.

    ``play`` is awaited under the lock; it returns ``False`` only when
    nothing was heard (suppressed duplicate, failed slice).  The budget is
    spent, the fingerprint remembered and ``record`` persisted only on
    successful playback.  At the cap nothing plays and False is returned so
    the caller enters terminal practice instead.
    """
    async with _assist_lock(tutor):
        if spent(tutor, question_id):
            logger.info("Assistance budget spent for question=%s; not emitting.", question_id)
            return False
        played = await play()
        if played is False:
            return False
        _steps(tutor)[question_id] = used(tutor, question_id) + 1
        if fingerprint_text is not None:
            remember_assisted_buffer(tutor, fingerprint_text, question_id)
        if record is not None:
            result = record()
            if inspect.isawaitable(result):
                await result
        return True


__all__ = [
    "ASSISTANCE_BUDGET",
    "bump_child_epoch",
    "child_epoch",
    "clear_assisted_buffer",
    "emit_assistance",
    "is_unchanged_buffer",
    "remember_assisted_buffer",
    "spent",
    "used",
]
