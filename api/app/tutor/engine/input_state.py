"""Student input state and provider-final settling for the turn loop.

The browser is the only process that knows whether a microphone permission
prompt is still unresolved or the typed panel has focus. It reports that state
through ``TutorInputStateFrame``; this module owns the small, timing-sensitive
reaction so the main processor does not keep growing.

Provider finals need the same kind of care: Deepgram can send a final and its
short tail as two segments. The first final must not grade the truncated one.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from ..text_utils import append_segment, merge_transcript

logger = logging.getLogger(__name__)

_INPUT_STATES = frozenset({"opening", "ready", "typing", "paused"})


def set_input_state(tutor: Any, state: str) -> None:
    """Pause coaching while the child is typing, the mic is opening, or held.

    The browser owns this state: it is the only process that knows whether a
    permission prompt is still open, the typed panel has focus, or the child
    pressed pause. Paused stands every timer down (idle coach, pause nudge,
    read-back cap) and drops any pending transcript, so nothing is graded
    while the child is away. A ready state re-arms the idle coach only after
    the first question has been asked, so a slow socket cannot start a
    silence timer early; leaving paused mid-read-back re-arms its cap.
    """
    if state not in _INPUT_STATES:
        return
    previous = getattr(tutor, "_input_state", "ready")
    tutor._input_state = state
    if state in {"opening", "typing", "paused"}:
        tutor._cancel_idle()
        tutor._cancel_pause_nudge()
        if state == "paused":
            tutor._cancel_readback_cap()
            tutor._cancel_pending_timer()
            tutor._pending_stt = ""
            tutor._last_interim = ""
        return
    if previous == "paused" and getattr(tutor, "_readback_mode", False):
        tutor._arm_readback_cap()
    if getattr(tutor, "_asked_first", False) and not tutor._assistant_speaking:
        tutor._arm_idle()


def arm_final_settle(tutor: Any) -> None:
    """Grade a provider final after one short tail-settle window."""
    text = merge_transcript(tutor._pending_stt, tutor._last_interim)
    if not text.strip():
        return
    tutor._cancel_pending_timer()
    now = time.monotonic()
    tutor._pending_epoch = tutor._grade_epoch
    tutor._pending_armed_at = now
    tutor._pending_armed_text = text
    # _flush_pending_stt adds stt_final_settle_s when a final is pending; set
    # the deadline to now so only that short settle is added.
    tutor._pending_deadline = now
    tutor._pending_speech_final = True
    tutor._pending_timer = asyncio.create_task(tutor._flush_pending_stt())


async def accumulate_provider_final(
    tutor: Any,
    text: str,
    *,
    is_final: bool,
    speech_final: bool,
    from_finalize: bool,
) -> None:
    """Hold a provider final for the one turn deadline.

    Deepgram can split one utterance into a final plus a short tail final a few
    milliseconds later. Committing on the first final grades the truncated
    segment and drops the tail. VAD stop already armed the deadline; accumulate
    here and let ``_flush_pending_stt`` decide once.
    """
    if is_final:
        tutor._pending_speech_final = True
    logger.debug(
        "Provider final (speech_final=%s from_finalize=%s): %r",
        speech_final,
        from_finalize,
        text,
    )
    tutor._pending_stt = append_segment(tutor._pending_stt, text)
    # The interim that preceded this final has been superseded; keeping it
    # made merge_transcript repeat the same clause when the provider's
    # formatting differed from its interim.
    tutor._last_interim = ""
    if tutor._vad_speaking:
        logger.debug("Holding provider final: the child is still speaking.")
    partial = (
        merge_transcript(tutor._readback_text, tutor._pending_stt)
        if tutor._readback_mode
        else tutor._pending_stt
    )
    await tutor.send(
        {
            "type": "transcript.partial",
            "text": partial,
            "heard": tutor.live_heard(partial),
        }
    )
    # Only a turn-ending final may use the short settle. A Deepgram segment
    # with speech_final=False is a phrase boundary; shortening the deadline
    # there would grade a child who paused mid-answer. Let the existing pause
    # deadline decide for a non-final segment.
    if not tutor._vad_speaking:
        if is_final:
            arm_final_settle(tutor)
        else:
            tutor._arm_confirmation_after_final()


__all__ = ["accumulate_provider_final", "arm_final_settle", "set_input_state"]
