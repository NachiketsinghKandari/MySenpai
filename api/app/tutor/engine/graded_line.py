"""Speak the line for one graded turn, without repeating it.

Kept out of ``tutor_processor`` so the turn loop stays under its size budget.
The only rule here: a graded continuation is played from the stored answer
clip when the span matches, and an already-said line is not repeated.
"""

from __future__ import annotations

import logging
from typing import Any

from app.tutor.text_utils import normalize

from ..pedagogy.coaching import copy_for
from ..pedagogy.continuation import continuation_span

logger = logging.getLogger(__name__)


async def speak_graded_line(
    tutor: Any,
    question: Any,
    result: Any,
    heard: str,
    *,
    repeat_attempt: bool,
) -> bool:
    """Speak ``result``'s line and return whether the child heard anything."""
    line = result.assistant_text
    if normalize(line) in tutor._said_lines and not repeat_attempt:
        logger.info("Skipped repeated line: %r", line[:60])
        return False
    if not line:
        return False

    if result.stage == "followup" and result.meta.get("follow_up"):
        # Two compiled clips instead of one uncached concatenation: the
        # verdict and the follow-up intro.
        copy = copy_for(tutor.session.language)
        intro = copy["followup_intro"].format(follow_up=result.meta["follow_up"])
        return await tutor.speak(
            line,
            echo_reference=False,
            pause_s=0.35,
            parts=[copy["complete"], intro],
            repeatable=repeat_attempt,
        )

    # A graded continuation is the same span the pause nudge already slices
    # from the stored answer. Play the slice here too instead of synthesizing.
    span = continuation_span(question, heard, language=tutor.session.language)
    if span is not None and normalize(span.text) == normalize(line):
        if await tutor._play_continuation_span(question, span, line):
            return True
    return await tutor.speak(
        line,
        echo_reference=False,
        pause_s=0.3,
        repeatable=repeat_attempt,
    )
