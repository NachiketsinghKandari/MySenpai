"""Correlated reveal playback: acknowledgement, fallback, read-back entry.

A reveal is sent before its audio and carries a unique ``reveal_id``.  The
read-back (mode ``say``) or the advance (any other mode) begins only on a
correlated ``playback.done`` acknowledgement — never on generic TTS
generation end — or on one bounded fallback timer, which stops the audio
first.  Acknowledgements are idempotent: stale, duplicate or
wrong-question ids are ignored.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from pipecat.frames.frames import InterruptionFrame
from pipecat.processors.frame_processor import FrameDirection

from ..pedagogy.grading import spoken_points
from ..pedagogy.question_content import display_points
from ..session.wire_serializer import MAX_PLAYBACK_ID_CHARS, PLAYBACK_REASONS

logger = logging.getLogger(__name__)

_FALLBACK_MIN_S = 15.0
_FALLBACK_MARGIN_S = 8.0


def pending_reveal(tutor: Any) -> dict[str, Any] | None:
    return getattr(tutor, "_pending_reveal", None)


def _completed_ids(tutor: Any) -> set[str]:
    done = getattr(tutor, "_completed_reveal_ids", None)
    if done is None:
        done = set()
        tutor._completed_reveal_ids = done
    return done


def reveal_active(tutor: Any, question_id: str | None = None) -> bool:
    pending = pending_reveal(tutor)
    if pending is None:
        return False
    return question_id is None or pending.get("question_id") == question_id


def _clip_seconds(tutor: Any, answer: str, marks: dict) -> float:
    duration_ms = marks.get("duration_ms") if isinstance(marks, dict) else None
    if duration_ms:
        return max(0.0, float(duration_ms) / 1000.0)
    return max(1.0, len(answer.split()) / 2.5)


async def _stop_audio(tutor: Any) -> None:
    """Stop current reveal audio before a fallback transition."""
    cancel = getattr(tutor, "_cancel_playback_end", None)
    if callable(cancel):
        try:
            cancel()
        except Exception:
            logger.debug("Playback-end cancel failed on reveal stop", exc_info=True)
    await tutor.send({"type": "assistant.stop"})
    push = getattr(tutor, "push_frame", None)
    if callable(push):
        try:
            await push(InterruptionFrame(), FrameDirection.DOWNSTREAM)
        except Exception:
            logger.debug("Reveal interruption push failed", exc_info=True)


async def begin_reveal(
    tutor: Any,
    question: Any,
    answer: str,
    *,
    mode: str = "say",
    action: str = "readback",
) -> str:
    """Send the reveal, speak the answer, arm the bounded fallback."""
    discard_pending(tutor)
    reveal_id = f"rev-{uuid.uuid4().hex}"
    marks: dict = {}
    answer_marks = getattr(tutor, "_answer_marks", None)
    if callable(answer_marks):
        try:
            marks = await answer_marks(answer) or {}
        except Exception:
            logger.debug("Answer marks lookup failed for the reveal", exc_info=True)
    await tutor.send(
        {
            "type": "answer.reveal",
            "question_id": question.id,
            "reveal_id": reveal_id,
            "answer": answer,
            "points": display_points(question),
            "mode": mode,
            **marks,
        }
    )
    pending: dict[str, Any] = {
        "reveal_id": reveal_id,
        "question_id": question.id,
        "answer": answer,
        "mode": mode,
        "action": action,
        "task": None,
    }
    tutor._pending_reveal = pending
    tutor._advance_after_reveal = "next" if action == "advance" else None
    tutor._graded_turn_text = ""
    tutor._graded_turn_at = 0.0
    # Record the model answer under the question it belongs to; a caller
    # that closes the question right after this must not re-file it.
    turn = getattr(tutor, "_turn", None)
    if callable(turn):
        try:
            turn("assistant", answer)
        except Exception:
            logger.debug("Could not record the reveal turn", exc_info=True)
    await tutor.speak(
        answer,
        echo_reference=False,
        repeatable=True,
        reveal=True,
        reveal_id=reveal_id,
        record=False,
    )
    delay = max(_FALLBACK_MIN_S, _clip_seconds(tutor, answer, marks) + _FALLBACK_MARGIN_S)
    pending["task"] = asyncio.create_task(_fallback_after(tutor, reveal_id, delay))
    return reveal_id


async def _fallback_after(tutor: Any, reveal_id: str, delay: float) -> None:
    try:
        await asyncio.sleep(delay)
    except asyncio.CancelledError:
        return
    pending = pending_reveal(tutor)
    if pending is None or pending.get("reveal_id") != reveal_id:
        return
    await complete_reveal(
        tutor,
        question_id=pending.get("question_id", ""),
        reveal_id=reveal_id,
        reason="fallback",
    )


def discard_pending(tutor: Any) -> None:
    """Forget any pending reveal (question change, shutdown)."""
    pending = pending_reveal(tutor)
    if pending is None:
        return
    task = pending.get("task")
    if task is not None and not task.done():
        task.cancel()
    tutor._pending_reveal = None
    tutor._advance_after_reveal = None


def _begin_readback_phase(tutor: Any, answer: str) -> None:
    tutor._readback_mode = True
    tutor._readback_text = ""
    tutor._readback_target = answer
    tutor._awaiting_echo = True
    tutor._graded_turn_text = ""
    tutor._graded_turn_at = 0.0
    arm = getattr(tutor, "_arm_readback_cap", None)
    if callable(arm):
        arm()


async def complete_reveal(tutor: Any, *, question_id: str, reveal_id: str, reason: str) -> bool:
    """Transition exactly once for the pending reveal; False when stale."""
    pending = pending_reveal(tutor)
    if pending is None or pending.get("reveal_id") != reveal_id:
        return False
    if question_id and pending.get("question_id") != question_id:
        return False
    if reveal_id in _completed_ids(tutor):
        return False
    tutor._pending_reveal = None
    _completed_ids(tutor).add(reveal_id)
    task = pending.get("task")
    if task is not None and not task.done() and task is not asyncio.current_task():
        task.cancel()
    await tutor.send(
        {
            "type": "answer.reveal.end",
            "question_id": pending.get("question_id", ""),
            "reveal_id": reveal_id,
        }
    )
    if reason == "fallback":
        # An old client may never ack; stop the audio before moving on.
        await _stop_audio(tutor)
    tutor._advance_after_reveal = None
    if pending.get("action") == "advance":
        advance = getattr(tutor, "_advance", None)
        if callable(advance):
            await advance("", advanced=True)
    else:
        _begin_readback_phase(tutor, str(pending.get("answer") or ""))
    return True


def _valid(question_id: Any, reveal_id: Any, reason: Any) -> bool:
    return (
        isinstance(question_id, str)
        and isinstance(reveal_id, str)
        and 0 < len(question_id) <= MAX_PLAYBACK_ID_CHARS
        and 0 < len(reveal_id) <= MAX_PLAYBACK_ID_CHARS
        and reason in PLAYBACK_REASONS
    )


async def handle_playback_done(tutor: Any, question_id: str, reveal_id: str, reason: str) -> bool:
    """Validate one ``playback.done`` ack and complete it idempotently."""
    if not _valid(question_id, reveal_id, reason):
        logger.info(
            "Ignored malformed playback.done question=%r reveal=%r reason=%r",
            str(question_id)[:40],
            str(reveal_id)[:40],
            reason,
        )
        return False
    return await complete_reveal(tutor, question_id=question_id, reveal_id=reveal_id, reason=reason)


async def enter_practice(tutor: Any, question: Any) -> bool:
    """Reveal the whole answer in say mode and wait for correlated playback."""
    answer = str(getattr(question, "expected_answer", "") or "").strip()
    if not answer:
        answer = " ".join(spoken_points(question)).strip()
    if not answer:
        return False
    await begin_reveal(tutor, question, answer, mode="say", action="readback")
    return True


__all__ = [
    "begin_reveal",
    "complete_reveal",
    "discard_pending",
    "enter_practice",
    "handle_playback_done",
    "pending_reveal",
    "reveal_active",
]
