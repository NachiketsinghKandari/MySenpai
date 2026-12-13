"""Play a preloaded answer slice for a graded continuation.

The slice is emitted outside the TTS sink, so the text event is sent here too:
otherwise the child hears a tutor line with nothing on screen.
"""

from __future__ import annotations

import logging
from typing import Any

from app.tutor.text_utils import normalize
from app.voice.word_marks import ALIGNMENT_VERSION

from ..pedagogy.coaching import ContinuationSpan
from ..pedagogy.continuation import continuation_wire
from ..pedagogy.question_content import model_answer

logger = logging.getLogger(__name__)


def _assistant_payload(
    tutor: Any, question: Any, span: ContinuationSpan, line: str, heard: str
) -> dict:
    """The text event for a sliced continuation, with its strip data."""
    payload: dict = {"type": "assistant", "text": line, "streaming": True}
    language = getattr(getattr(tutor, "session", None), "language", "en") or "en"
    wire = continuation_wire(question, heard, language=language, span=span)
    if wire is not None:
        payload["continuation"] = wire
    return payload


async def play_continuation_span(
    tutor: Any, question: Any, span: ContinuationSpan, line: str, heard: str = ""
) -> bool:
    """Play the slice when it addresses the answer exactly, else return False.

    Returns False when the clip is missing, the marks are the local envelope
    rather than the aligned ones, or the span does not address the clip
    exactly. The caller then speaks the line normally.
    """
    clip_for = getattr(tutor, "clip_for", None)
    play_clip = getattr(tutor, "play_clip", None)
    if clip_for is None or play_clip is None:
        return False
    answer = model_answer(question)
    if not answer:
        return False
    try:
        clip = await clip_for(answer)
    except Exception:  # noqa: BLE001 - a fallback line is always allowed
        logger.warning("Continuation clip lookup failed; speaking live", exc_info=True)
        return False
    if clip is None:
        logger.info(
            "No stored answer clip; the continuation will be synthesized live. "
            "Run the prewarm job to make overlaps free."
        )
        return False
    if clip.marks_source != ALIGNMENT_VERSION:
        logger.info(
            "Answer clip has envelope marks (%s), not aligned marks; "
            "falling back to live speech.",
            clip.marks_source,
        )
        return False
    marks = clip.words.words
    if len(marks) != len(answer.split()):
        logger.info(
            "Answer clip has %d marks but %d tokens; falling back to live speech.",
            len(marks),
            len(answer.split()),
        )
        return False
    if span.start < 0 or span.end <= span.start or span.end > len(marks):
        return False
    start_ms = marks[span.start].start_ms
    end_ms = marks[span.end - 1].end_ms
    try:
        played = await play_clip(clip.slice_pcm(start_ms, end_ms), text=line)
    except Exception:  # noqa: BLE001 - fall back to live speech
        logger.debug("Continuation slice playback failed", exc_info=True)
        return False
    if played:
        await tutor.send(_assistant_payload(tutor, question, span, line, heard))
        tutor._said_lines.add(normalize(line))
        tutor._last_coach_line = line
    return played
