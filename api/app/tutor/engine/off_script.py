"""Off-script handling for the turn loop: semantic fallback and intents.

Extracted from ``TutorProcessor`` so the baselined engine file does not grow
(same pattern as ``reveal_playback``/``slot_turn``): these functions take the
tutor and drive its existing seams — timers, DB hand-off, ``speak``.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from app.settings import get_settings
from app.tutor.text_utils import count_words, normalize

from ..pedagogy.coaching import copy_for, doubt_line, is_explicit_help
from ..pedagogy.coverage import check_coverage
from ..pedagogy.grading import _strip_trap, assess_chunks, chunk_labels, find_trap
from ..pedagogy.intents import doubt_term, is_back_request, is_pin_request, is_repeat_request
from . import reveal_playback

logger = logging.getLogger(__name__)

# A doubt explains one term; three per question is already a lesson, not a
# pattern to extract the whole model answer through.
MAX_DOUBTS_PER_QUESTION = 3


def pins(tutor: Any) -> list[str]:
    """Question ids the child asked to come back to, in pin order."""
    stored = getattr(tutor, "_pinned_ids", None)
    if stored is None:
        stored = tutor._pinned_ids = []
    return stored


def _revisited(tutor: Any) -> set[str]:
    stored = getattr(tutor, "_revisited_ids", None)
    if stored is None:
        stored = tutor._revisited_ids = set()
    return stored


def _reset_coach(tutor: Any, question_id: str) -> None:
    """Fresh assistance budget for a reopened question (in-memory counts)."""
    steps = getattr(tutor, "_coach_steps", None)
    if isinstance(steps, dict):
        steps.pop(question_id, None)
    counts = getattr(tutor, "_doubt_counts", None)
    if isinstance(counts, dict):
        counts.pop(question_id, None)


def _cancel_turn_tasks(tutor: Any) -> None:
    tutor._cancel_idle()
    tutor._cancel_pending_timer()
    tutor._cancel_pause_nudge()
    tutor._cancel_slot_correction()
    reveal_playback.discard_pending(tutor)
    tutor._advance_after_reveal = None
    tutor._cancel_reveal_advance()
    cancel_playback = getattr(tutor, "_cancel_playback_end", None)
    if callable(cancel_playback):
        cancel_playback()
    tutor._pending_stt = ""
    tutor._last_interim = ""
    tutor._pending_speech_final = False


async def semantic_fallback(
    tutor: Any, question: Any, progress: Any, text: str
) -> list[str] | None:
    """Semantic coverage for points the deterministic matcher missed.

    Fallback-only and additive (see coverage.py): runs only with an LLM
    ready, never on explicit help, and only when assess_chunks left a
    point missing or near. ``evaluate_answer`` applies the union. The live
    budget is 0.6s — inside a spoken turn, a slow model must never hold the
    reply hostage; on timeout the deterministic result stands.
    """
    settings = get_settings()
    if not getattr(settings, "semantic_grader_enabled", True):
        return None
    if not settings.llm_ready or is_explicit_help(text):
        return None
    if count_words(text) < 3:
        return None
    trap = find_trap(getattr(question, "traps", None) or [], text)
    assessment_text = _strip_trap(text, trap) if trap else text
    landed = set(progress.landed_labels or [])
    prior = {
        label: str(
            (progress.chunk_states or {}).get(label)
            or ("correct" if label in landed else "missing")
        )
        for label in chunk_labels(question)
    }
    states = assess_chunks(question, assessment_text, prior)
    if not any(state in {"missing", "near"} for state in states.values()):
        return None
    ledger = getattr(tutor, "ledger", None)
    if ledger is not None:
        ledger.count_llm()
    try:
        covered = await check_coverage(
            question,
            assessment_text,
            language=tutor.session.language,
            timeout_s=min(
                0.6,
                getattr(settings, "semantic_grader_timeout_s", 1.2),
            ),
        )
    except Exception:
        logger.warning("Semantic coverage fallback skipped", exc_info=True)
        return None
    if covered:
        added = [
            label for label in covered if states.get(label) in {"missing", "near"}
        ]
        if added:
            logger.info(
                "semantic coverage question=%s added=%s", question.id, added
            )
    return covered


async def go_back(tutor: Any, text: str = "") -> bool:
    """Reopen the previous question and ask it again (voice "go back")."""
    if not tutor._current() or tutor.index <= 0:
        return False
    target = tutor.index - 1
    while target >= 0 and tutor.questions[target].id not in tutor.progress:
        target -= 1
    if target < 0:
        return False
    if text:
        await tutor._run_db(lambda: tutor._turn("student", text))
    _cancel_turn_tasks(tutor)
    if not await tutor._run_db(lambda: tutor._reopen_at(target)):
        return False
    _reset_coach(tutor, tutor.questions[target].id)
    await tutor.ask_current()
    return True


async def revisit_pinned(tutor: Any, intro: str) -> bool:
    """Reopen the first not-yet-revisited pinned question; one-shot each."""
    stored = pins(tutor)
    visited = _revisited(tutor)
    while stored:
        pinned_id = stored.pop(0)
        if pinned_id in visited:
            continue
        position = next(
            (i for i, item in enumerate(tutor.questions) if item.id == pinned_id),
            None,
        )
        if position is None:
            continue
        if await tutor._run_db(lambda pos=position: tutor._reopen_at(pos)):
            visited.add(pinned_id)
            _reset_coach(tutor, pinned_id)
            await tutor.ask_current(intro=intro)
            return True
    return False


async def _answer_doubt(
    tutor: Any, current: Any, text: str, source: str, term: str
) -> bool:
    """Answer a meaning doubt from the chapter, then resume the question."""
    question_now, progress_now = current
    counts = getattr(tutor, "_doubt_counts", None)
    if counts is None:
        counts = tutor._doubt_counts = {}
    if int(counts.get(question_now.id, 0)) >= MAX_DOUBTS_PER_QUESTION:
        return False
    states_now = progress_now.chunk_states or {}
    fallback = next(
        (
            label
            for label in chunk_labels(question_now)
            if str(states_now.get(label) or "") not in {"correct", "assisted"}
        ),
        "",
    )
    line = doubt_line(
        question_now,
        term,
        fallback_label=fallback,
        language=tutor.session.language,
    )
    if not line:
        return False
    counts[question_now.id] = int(counts.get(question_now.id, 0)) + 1
    await tutor._run_db(
        lambda: (
            tutor._turn("student", text),
            tutor._observe(question_now, "doubt", term or fallback, line),
        )
    )
    await tutor.send({"type": "transcript.final", "text": text, "source": source})
    await tutor.speak(line, echo_reference=False, repeatable=True)
    await tutor.speak_question_prompt(question_now)
    return True


async def _park_pin(tutor: Any, current: Any, text: str, source: str) -> None:
    """Park the current question: no grade, no reveal — just move on.

    The question stays incomplete and is revisited at lesson end. The ack
    copy is the next question's intro, so the child hears "Saved…" then the
    next prompt in one breath.
    """
    question_now, progress_now = current
    if question_now.id not in pins(tutor):
        pins(tutor).append(question_now.id)
    await tutor._run_db(
        lambda: (
            tutor._turn("student", text),
            tutor._observe(question_now, "pin", question_now.id),
        )
    )
    await tutor.send({"type": "transcript.final", "text": text, "source": source})
    _cancel_turn_tasks(tutor)
    await tutor._run_db(
        lambda: tutor._close_and_advance(
            question_now, progress_now, complete=False
        )
    )
    ack = copy_for(tutor.session.language).get("pinned", "")
    await tutor._advance(ack, advanced=True)


def intent_fresh(tutor: Any, text: str) -> bool:
    """Duplicate guard for handled intents (same 8s window as grading).

    Providers emit a cheap final plus a polished final for one utterance;
    without this a duplicated typed "go back" would walk back two
    questions. Returns False when this is the same intent as the last one.
    """
    current = normalize(text)
    previous = getattr(tutor, "_intent_turn_text", "")
    at = float(getattr(tutor, "_intent_turn_at", 0.0) or 0.0)
    if previous and time.monotonic() - at < 8.0 and (
        current == previous or previous in current or current in previous
    ):
        return False
    tutor._intent_turn_text = current
    tutor._intent_turn_at = time.monotonic()
    return True


async def stop_from_readback(tutor: Any, text: str, source: str) -> None:
    """"Stop" inside read-back: end the session, never file it as a read."""
    tutor._cancel_readback_cap()
    tutor._readback_mode = False
    tutor._readback_text = ""
    tutor._readback_target = ""
    tutor._awaiting_echo = False
    await tutor.send({"type": "transcript.final", "text": text, "source": source})
    await tutor.speak(
        copy_for(tutor.session.language).get("stop", "Okay. Let's stop here."),
        echo_reference=False,
    )
    await tutor.finalize()


async def leave_reveal_for_intent(tutor: Any, text: str, source: str) -> None:
    """Cancel a pending reveal, then dispatch the intent in its place."""
    reveal_playback.discard_pending(tutor)
    tutor._cancel_readback_cap()
    tutor._advance_after_reveal = None
    await dispatch(tutor, text, source)


async def leave_readback_for_intent(tutor: Any, text: str, source: str) -> None:
    """Leave read-back mode, then dispatch — the phrase is never merged."""
    tutor._cancel_readback_cap()
    tutor._readback_mode = False
    tutor._readback_text = ""
    tutor._readback_target = ""
    tutor._awaiting_echo = False
    await dispatch(tutor, text, source)


async def dispatch(tutor: Any, text: str, source: str) -> str | None:
    """Route one off-script utterance. Returns "handled" or None.

    "handled" means the turn is consumed as navigation and must not be
    graded (repeat, doubt, go-back, pin). None means ordinary grading.
    The caller owns the duplicate-intent guard across all branches.
    """
    current = tutor._current()
    if is_repeat_request(text):
        if (
            current
            and not tutor._assistant_speaking
            and not tutor._readback_mode
            and reveal_playback.pending_reveal(tutor) is None
        ):
            await tutor._run_db(lambda: tutor._turn("student", text))
            await tutor.send(
                {"type": "transcript.final", "text": text, "source": source}
            )
            await tutor.speak_question_prompt(current[0])
        return "handled"
    term = doubt_term(text)
    if term is not None:
        answered = bool(current) and await _answer_doubt(
            tutor, current, text, source, term
        )
        if not answered and current:
            # No authored line for this doubt (or the doubt budget is
            # spent): re-ask the prompt instead of silence.
            await tutor.speak_question_prompt(current[0])
        return "handled"
    if is_back_request(text):
        if not await go_back(tutor, text) and current:
            await tutor.speak_question_prompt(current[0])
        return "handled"
    if is_pin_request(text):
        if current:
            await _park_pin(tutor, current, text, source)
        return "handled"
    return None
