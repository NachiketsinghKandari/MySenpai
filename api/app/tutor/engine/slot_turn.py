"""Fast slot-correction trigger for the voice tutor.

A slot correction names the one missing required word right after the child
stops speaking, instead of waiting for the 2 s turn deadline.  All of the
scheduling and gate logic lives here so ``tutor_processor.py`` only gains
call sites: the processor passes itself as the first argument and this
module reads/writes its private state, mirroring ``assistance.py`` and
``reveal_playback.py``.

The detector itself is owned by the pedagogy workstream
(``pedagogy/slot_correction.py``).  It is imported lazily so this module
stays importable (and the feature simply never fires) while that module
does not exist yet, and so tests can monkeypatch
``slot_turn.detect_slot_correction`` with a canned fake.  Contract:
``detect_slot_correction(question, heard, *, language="en",
previous_text="") -> SlotCorrection | None`` where the correction carries
``span`` (``.start``/``.end``/``.text``), ``line`` (``= span.text``),
``bag_token`` and ``sentence_index``.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from types import SimpleNamespace
from typing import Any

from app.settings import get_settings
from app.tutor.text_utils import merge_transcript, normalize

from ..pedagogy.grading import chunk_labels, is_comparison_question, matched_labels
from . import assistance, reveal_playback

_DEFAULT_GET_SETTINGS = get_settings
try:  # Owned by the pedagogy workstream; absent until it lands.
    from ..pedagogy.slot_correction import detect_slot_correction
except Exception:  # noqa: BLE001 - feature stays off without the detector
    detect_slot_correction = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


def _settings_obj() -> Any:
    """Settings object, honouring the tutor_processor monkeypatch seam."""
    try:
        from . import tutor_processor

        fn = getattr(tutor_processor, "get_settings", None)
        if fn is not None and fn is not _DEFAULT_GET_SETTINGS:
            obj = fn()
            if obj is not None:
                return obj
    except Exception:  # noqa: BLE001 - fall back to this module's settings
        pass
    try:
        return get_settings()
    except Exception:  # noqa: BLE001 - defaults below keep the tutor alive
        return SimpleNamespace()


def _config() -> SimpleNamespace:
    settings = _settings_obj()
    try:
        delay = float(getattr(settings, "slot_correction_delay_s", 0.35) or 0.35)
    except (TypeError, ValueError):
        delay = 0.35
    try:
        max_used = int(getattr(settings, "slot_correction_max_budget_used", 1))
    except (TypeError, ValueError):
        max_used = 1
    return SimpleNamespace(
        enabled=bool(getattr(settings, "slot_correction_enabled", False)),
        shadow=bool(getattr(settings, "slot_correction_shadow", False)),
        delay_s=min(1.0, max(0.2, delay)),
        max_budget_used=max_used,
    )


def _detector() -> Any:
    fn = globals().get("detect_slot_correction")
    if fn is not None:
        return fn
    try:
        from ..pedagogy.slot_correction import (
            detect_slot_correction as real,
        )
    except Exception:  # noqa: BLE001 - detector not landed yet
        return None
    globals()["detect_slot_correction"] = real
    return real


def _corrected(proc: Any) -> set:
    done = getattr(proc, "_slot_corrected", None)
    if done is None:
        done = set()
        try:
            proc._slot_corrected = done
        except Exception:  # noqa: BLE001 - a frozen fake keeps its own set
            pass
    return done


def cancel_slot_correction(proc: Any) -> None:
    """Cancel a scheduled fast-path slot check, if one is pending."""
    task = getattr(proc, "_slot_task", None)
    try:
        current = asyncio.current_task()
    except RuntimeError:
        current = None
    if task is not None and not task.done() and task is not current:
        task.cancel()
    try:
        proc._slot_task = None
    except Exception:  # noqa: BLE001 - read-only fake
        pass


def _buffer(proc: Any) -> str:
    return merge_transcript(
        getattr(proc, "_pending_stt", "") or "",
        getattr(proc, "_last_interim", "") or "",
    )


def _current_question(proc: Any, question: Any = None) -> Any:
    if question is not None:
        return question
    current = getattr(proc, "_current", None)
    if callable(current):
        try:
            pair = current()
        except Exception:  # noqa: BLE001 - fall through to list access
            pair = None
        if pair:
            return pair[0]
    questions = getattr(proc, "questions", None) or []
    index = int(getattr(proc, "index", 0) or 0)
    if 0 <= index < len(questions):
        return questions[index]
    return None


def _is_blocked(proc: Any, source: str) -> bool:
    """Finished/inactive, speech in progress, lock, read-back, reveal."""
    if getattr(proc, "finished", False):
        return True
    session = getattr(proc, "session", None)
    if getattr(session, "status", "active") != "active":
        return True
    if getattr(proc, "_vad_speaking", False) or getattr(
        proc, "_assistant_speaking", False
    ):
        return True
    # The graded path already holds the turn lock (handle_student_text);
    # skipping the check there only, the same lock would veto every
    # graded-line slot correction.
    lock = getattr(proc, "lock", None)
    locked = getattr(lock, "locked", None)
    if source != "graded" and callable(locked) and locked():
        return True
    if getattr(proc, "_readback_mode", False):
        return True
    if getattr(proc, "_advance_after_reveal", None):
        return True
    return reveal_playback.pending_reveal(proc) is not None


def _record_slot(proc: Any, question: Any, line: str, key: tuple) -> None:
    """Persist one slot correction; only called after successful playback."""
    _corrected(proc).add(key)
    recorder = getattr(proc, "_record_coach", None)
    if callable(recorder):
        recorder(question, SimpleNamespace(reason="slot_correction", text=line))


async def _speak_fallback(proc: Any, line: str) -> bool:
    speak = getattr(proc, "speak", None)
    if not callable(speak):
        return False
    try:
        played = await speak(line, echo_reference=False, pause_s=0.3)
    except TypeError:
        played = await speak(line)
    return played is not False


async def _play_slot(
    proc: Any, question: Any, correction: Any, line: str, key: tuple
) -> bool:
    """Slice the correction line when possible, else speak it live."""
    if key in _corrected(proc):
        return False
    span = getattr(correction, "span", None)
    player = getattr(proc, "_play_continuation_span", None)
    if span is not None and callable(player):
        try:
            if await player(question, span, line):
                return True
        except Exception:  # noqa: BLE001 - falling back to live speech
            logger.debug("Slot slice playback failed", exc_info=True)
    return await _speak_fallback(proc, line)


def _resolve_gate(
    proc: Any, heard: str | None, source: str, snapshot: str | None,
    epoch: int | None, question: Any, question_id: str | None, config: Any,
) -> tuple[Any, str, str] | None:
    """Current question, heard text and budget after the early gates."""
    resolved = _current_question(proc, question)
    if resolved is None or is_comparison_question(resolved):
        return None
    qid = str(getattr(resolved, "id", "") or question_id or "")
    if question_id is not None and qid != str(question_id):
        return None
    if source == "vad_stop" or snapshot is not None or epoch is not None:
        if epoch is not None and assistance.child_epoch(proc) != epoch:
            return None
        if snapshot is not None and normalize(_buffer(proc)) != normalize(snapshot):
            return None
    text = heard if heard and str(heard).strip() else _buffer(proc)
    if not str(text or "").strip():
        return None
    labels = chunk_labels(resolved)
    if labels:
        landed = set(matched_labels(getattr(resolved, "recall_chunks", None) or [], text))
        current = proc._current() if callable(getattr(proc, "_current", None)) else None
        if current:
            landed |= set(getattr(current[1], "landed_labels", None) or [])
        if set(labels) <= landed:
            return None
    if assistance.used(proc, qid) > config.max_budget_used:
        return None
    return resolved, qid, str(text)


async def _detect_correction(
    proc: Any, question: Any, text: str, source: str
) -> Any:
    detector = _detector()
    if detector is None:
        return None
    language = getattr(getattr(proc, "session", None), "language", "en") or "en"
    # Graded turns have already overwritten _graded_turn_text with this
    # text; passing it would trip the detector's repetition guard on the
    # very turn being graded.
    previous = (
        "" if source == "graded" else getattr(proc, "_graded_turn_text", "") or ""
    )
    try:
        correction = detector(
            question, text, language=language, previous_text=str(previous)
        )
        if inspect.isawaitable(correction):
            correction = await correction
    except Exception:  # noqa: BLE001 - a detector fault must not kill a turn
        logger.debug("Slot correction detector failed", exc_info=True)
        return None
    return correction


def _line_token(correction: Any) -> tuple[str, str]:
    line = str(
        getattr(correction, "line", None)
        or getattr(getattr(correction, "span", None), "text", None)
        or ""
    ).strip()
    return line, str(getattr(correction, "bag_token", "") or "")


async def maybe_fire_slot_correction(
    proc: Any,
    heard: str | None = None,
    *,
    source: str = "manual",
    snapshot: str | None = None,
    epoch: int | None = None,
    question: Any = None,
    question_id: str | None = None,
) -> bool:
    """Emit a slot correction for the current buffer, when every gate passes.

    Returns True only when a correction line was actually spoken (and the
    shared assistance budget spent).  Never cancels the pending turn timer:
    the deadline still grades, and the assistance fingerprint suppresses a
    re-grade of the unchanged buffer.
    """
    config = _config()
    if not config.enabled:
        return False
    if _is_blocked(proc, source):
        return False
    gate = _resolve_gate(proc, heard, source, snapshot, epoch, question, question_id, config)
    if gate is None:
        return False
    resolved, qid, text = gate
    correction = await _detect_correction(proc, resolved, text, source)
    if correction is None:
        return False
    line, token = _line_token(correction)
    if not line:
        return False
    key = (qid, token)
    if key in _corrected(proc):
        return False
    if config.shadow:
        logger.info(
            "slot_shadow would_fire token=%r line=%r source=%s", token, line, source
        )
        return False
    logger.info(
        "slot correction question=%s token=%r source=%s say=%r", qid, token, source, line
    )

    async def play() -> bool:
        return await _play_slot(proc, resolved, correction, line, key)

    return await assistance.emit_assistance(
        proc,
        qid,
        play,
        record=lambda: _record_slot(proc, resolved, line, key),
        fingerprint_text=str(text),
    )


async def _slot_after(
    proc: Any, delay: float, epoch: int, snapshot: str, qid: str | None
) -> None:
    try:
        await asyncio.sleep(delay)
    except asyncio.CancelledError:
        return
    if getattr(proc, "_slot_task", None) is asyncio.current_task():
        try:
            proc._slot_task = None
        except Exception:  # noqa: BLE001 - read-only fake
            pass
    await maybe_fire_slot_correction(
        proc, None, source="vad_stop", snapshot=snapshot, epoch=epoch, question_id=qid
    )


def schedule_slot_correction(proc: Any) -> None:
    """Arm the fast path after a VAD stop; replaces any pending check."""
    cancel_slot_correction(proc)
    config = _config()
    if not config.enabled:
        return
    buffer = _buffer(proc)
    if not buffer.strip():
        return
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return
    question = _current_question(proc)
    qid = str(getattr(question, "id", "") or "") or None
    snapshot = normalize(buffer)
    proc._slot_task = asyncio.create_task(
        _slot_after(proc, config.delay_s, assistance.child_epoch(proc), snapshot, qid)
    )


__all__ = [
    "cancel_slot_correction",
    "maybe_fire_slot_correction",
    "schedule_slot_correction",
]
