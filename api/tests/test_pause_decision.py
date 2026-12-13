"""The one pause decision: nudge a mid-answer pause, grade a finished turn.

Continuation literals are hard-coded from the repair plan: overlap of two
surface tokens plus two new tokens by default, extended only to avoid a
dangling phrase (never beyond four new tokens).
"""

from __future__ import annotations

import array
import asyncio
import logging
from types import SimpleNamespace

import pytest
from factories import seeded_question

from app.providers.deepgram.word_alignment import ALIGNMENT_VERSION, ENVELOPE_VERSION
from app.tutor.engine import assistance, slot_turn
from app.tutor.engine.input_state import set_input_state
from app.tutor.engine.graded_line import speak_graded_line
from app.tutor.engine.tutor_processor import TutorProcessor
from app.tutor.pedagogy.continuation import ContinuationSpan, advances_answer
from app.tutor.pedagogy.grading import evaluate_answer
from app.tutor.text_utils import merge_transcript, normalize
from app.voice.speech_assets import SAMPLE_RATE, TTSClip
from app.voice.word_marks import WordMarks

ANSWER = (
    "Photosynthesis is the process in which green plants use sunlight, "
    "carbon dioxide and water to make their own food, which is glucose, "
    "and release oxygen."
)

LIT_AFTER_PROCESS = "the process in which green plants"
LIT_AFTER_SUNLIGHT = "use sunlight, carbon dioxide"
LIT_AFTER_WATER = "and water to make their own food,"


def _clip(answer: str, source: str = ALIGNMENT_VERSION) -> TTSClip:
    tokens = answer.split()
    marks = WordMarks.build(
        tokens,
        [index * 200 for index in range(len(tokens))],
        text=answer,
        duration_ms=len(tokens) * 200,
        source=source,
    )
    return TTSClip(
        cache_key="answer",
        text=answer,
        language="en",
        sample_rate=SAMPLE_RATE,
        duration_ms=len(tokens) * 200,
        words=marks,
        pcm=array.array("h", [0] * int(SAMPLE_RATE * len(tokens) * 0.2)),
        marks_source=source,
    )


def _question(answer: str = ANSWER) -> SimpleNamespace:
    return SimpleNamespace(
        id="q1",
        kind="recall",
        expected_answer=answer,
        recall_chunks=[
            {
                "label": "photosynthesis is the process",
                "spoken": "photosynthesis is the process",
            },
            {"label": "green plants use sunlight", "spoken": "green plants use sunlight"},
            {"label": "carbon dioxide and water", "spoken": "carbon dioxide and water"},
            {"label": "make their own food", "spoken": "make their own food"},
            {"label": "glucose", "spoken": "glucose"},
            {"label": "release oxygen", "spoken": "release oxygen"},
        ],
        prompt="What is photosynthesis?",
    )


def _tutor(question: SimpleNamespace, *, text: str = "") -> TutorProcessor:
    tutor = object.__new__(TutorProcessor)
    tutor.finished = False
    tutor.session = SimpleNamespace(id="ses-test", status="active", language="en")
    tutor.stt_provider = "sarvam"
    tutor._assistant_speaking = False
    tutor._vad_speaking = False
    tutor._pending_stt = text
    tutor._last_interim = ""
    tutor._last_interim_at = 0.0
    tutor._coach_question_id = question.id
    tutor._coach_steps = {}
    tutor._child_speech_epoch = 0
    tutor._buffer_fingerprint = None
    tutor._last_coach_at = 0.0
    tutor._last_coach_line = ""
    tutor._pause_nudge_at = 0.0
    tutor._said_lines = set()
    tutor._pending_obs = []
    tutor._pending_turns = []
    tutor._readback_mode = False
    tutor._readback_text = ""
    tutor._readback_target = ""
    tutor._awaiting_echo = False
    tutor._slot_task = None
    tutor._slot_corrected = set()
    tutor._graded_turn_text = ""
    tutor._graded_turn_at = 0.0
    tutor._pending_reveal = None
    tutor._advance_after_reveal = None
    tutor.questions = [question]
    tutor.index = 0
    tutor.sent = []

    async def send(payload: dict) -> None:
        tutor.sent.append(payload)

    tutor.send = send  # type: ignore[method-assign]
    tutor.lock = asyncio.Lock()
    progress = SimpleNamespace(stage="collect", landed_labels=[], attempts=0)
    tutor._current = lambda: (question, progress)
    tutor.graded: list[tuple[str, str]] = []
    tutor.spoken: list[str] = []

    async def run_db(work):
        return work()

    tutor._run_db = run_db
    tutor._record_pause_nudge = lambda *args, **kwargs: None

    async def speak(line: str, **kwargs) -> bool:
        # Mirror the real sink: a spoken line is remembered so the next nudge
        # does not repeat it verbatim.
        tutor.spoken.append(line)
        tutor._said_lines.add(normalize(line))
        return True

    async def grade(line: str, source: str = "sarvam") -> None:
        tutor.graded.append((line, source))

    tutor.speak = speak
    tutor.handle_student_text = grade
    return tutor


class _Settings:
    pause_nudge_min_words = 3
    pause_nudge_cooldown_s = 0.0
    semantic_grader_timeout_s = 0.9
    slot_correction_enabled = False
    slot_correction_shadow = False
    slot_correction_delay_s = 0.35
    slot_correction_max_budget_used = 1


def _patch_settings(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.tutor.engine.tutor_processor.get_settings", lambda: _Settings()
    )


def test_a_mid_answer_pause_is_nudged_not_graded(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.spoken == [LIT_AFTER_PROCESS]
    assert tutor.graded == []
    assert tutor._coach_steps == {"q1": 1}


def test_a_filler_inside_the_answer_still_gets_the_continuation(monkeypatch):
    """A spoken "uh" is not a new word; it must not break the pause nudge."""
    _patch_settings(monkeypatch)
    heard = "Photosynthesis is the process, uh"
    tutor = _tutor(_question(), text=heard)

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.spoken == [LIT_AFTER_PROCESS]
    assert tutor.graded == []


def test_only_words_that_advance_the_answer_restart_the_pause():
    q = _question()
    assert not advances_answer(
        q,
        "Photosynthesis is the process",
        "Photosynthesis is the process, uh",
    )
    assert not advances_answer(
        q,
        "Photosynthesis is the process",
        "Photosynthesis is the process, uh, in which",
    )
    assert advances_answer(
        q,
        "Photosynthesis is the process",
        "Photosynthesis is the process in which green plants",
    )


def test_a_filler_does_not_restart_the_tutor_timer():
    tutor = _tutor(_question())
    assert tutor._transcript_advanced(
        "Photosynthesis is the process",
        "Photosynthesis is the process, uh",
    ) is False
    assert tutor._transcript_advanced(
        "Photosynthesis is the process",
        "Photosynthesis is the process in which green plants",
    ) is True


def test_a_complete_answer_is_graded_not_nudged(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text=ANSWER)

    asyncio.run(tutor._decide_pending(ANSWER))

    assert tutor.spoken == []
    assert tutor.graded == [(ANSWER, "sarvam")]


def test_a_later_fragment_is_continued_from_its_frontier(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="green plants use sunlight")

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.spoken == [LIT_AFTER_SUNLIGHT]
    assert tutor.graded == []


def test_an_unchanged_buffer_is_not_renudged_or_regraded(monkeypatch):
    """Same text, same speech epoch: wait on idle, spend nothing again."""
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    first = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))
    second = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert first is True
    assert second is True
    assert tutor.spoken == [LIT_AFTER_PROCESS]
    assert tutor.graded == []
    assert tutor._coach_steps == {"q1": 1}

    # A deliberate repeat in a new speech epoch is a new turn: the same
    # continuation is already said, so the pause body hands over to grading.
    assistance.bump_child_epoch(tutor)
    third = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))
    assert third is False
    assert tutor.spoken == [LIT_AFTER_PROCESS]


def test_an_unchanged_buffer_deadline_does_not_grade_again(monkeypatch):
    _patch_settings(monkeypatch)
    heard = "Photosynthesis is the process"
    tutor = _tutor(_question(), text=heard)

    asyncio.run(tutor._decide_pending(heard))
    asyncio.run(tutor._decide_pending(heard))

    assert tutor.graded == []
    assert tutor.spoken == [LIT_AFTER_PROCESS]
    # The buffer is retained for the eventual grade, not cleared by the nudge.
    assert tutor._pending_stt == heard


def test_a_spent_unchanged_buffer_is_not_retained_for_idle(monkeypatch):
    """Cap spent: the unchanged rule must not strand the buffer on idle."""
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    first = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))
    assert first is True
    assert tutor.spoken == [LIT_AFTER_PROCESS]
    assert tutor._coach_steps == {"q1": 1}

    # Same buffer, same speech epoch, but the shared budget is now spent:
    # hand over to grading (which enters practice) instead of retaining.
    tutor._coach_steps = {"q1": 3}
    second = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert second is False
    assert tutor.spoken == [LIT_AFTER_PROCESS]
    assert tutor._coach_steps == {"q1": 3}


def test_idle_at_the_cap_with_a_retained_buffer_enters_practice(monkeypatch):
    """Words retained in the buffer are attempts enough to reveal practice."""
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")
    tutor._coach_steps = {"q1": 3}
    tutor._pending_reveal = None

    asyncio.run(tutor._coach_on_silence_body())

    reveal = next(p for p in tutor.sent if p["type"] == "answer.reveal")
    assert reveal["mode"] == "say"
    assert reveal["answer"] == ANSWER
    assert reveal["question_id"] == "q1"
    assert reveal["reveal_id"]
    assert tutor.spoken == [ANSWER]
    assert tutor._coach_steps == {"q1": 3}
    assert tutor._readback_mode is False

    assert asyncio.run(
        tutor.handle_playback_done("q1", reveal["reveal_id"], "ended")
    ) is True
    assert tutor._readback_mode is True


def test_sarvam_and_deepgram_share_the_decision(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    tutor.stt_provider = "deepgram"
    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.spoken == [LIT_AFTER_PROCESS]
    assert tutor.graded == []


def test_an_aligned_answer_clip_is_sliced_instead_of_synthesized(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")
    played: list[tuple[TTSClip, str]] = []
    answer_clip = _clip(ANSWER)

    async def clip_for(text: str) -> TTSClip:
        assert text == ANSWER
        return answer_clip

    async def play_clip(clip: TTSClip, *, text: str = "") -> bool:
        played.append((clip, text))
        return True

    tutor.clip_for = clip_for
    tutor.play_clip = play_clip

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.spoken == []
    assert len(played) == 1
    clip, text = played[0]
    assert text == LIT_AFTER_PROCESS
    # The slice bypasses the TTS sink, so the tutor text must be sent here or
    # the child hears the line with nothing on screen.
    assert tutor.sent == [
        {
            "type": "assistant",
            "text": LIT_AFTER_PROCESS,
            "streaming": True,
            "continuation": {
                "tokens": ANSWER.split(),
                "heard_up_to": 4,
                "span_start": 2,
                "span_end": 8,
            },
        }
    ]
    # A delayed final may grade the same continuation; the duplicate guard
    # must know the slice already spoke it.
    assert normalize(text) in tutor._said_lines
    # Span [2, 8): marks 2 through 7 of the stored answer clip.
    marks = answer_clip.words.words
    expected_ms = marks[7].end_ms - marks[2].start_ms
    assert abs(clip.duration_ms - expected_ms) <= 2


def test_envelope_marks_fall_back_to_live_speech(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")
    played: list[TTSClip] = []
    answer_clip = _clip(ANSWER, source=ENVELOPE_VERSION)

    async def clip_for(text: str) -> TTSClip:
        return answer_clip

    async def play_clip(clip: TTSClip, *, text: str = "") -> bool:
        played.append(clip)
        return True

    tutor.clip_for = clip_for
    tutor.play_clip = play_clip

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert played == []
    assert tutor.spoken == [LIT_AFTER_PROCESS]


def test_a_nudge_keeps_the_words_for_the_eventual_grade(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    asyncio.run(tutor._decide_pending("Photosynthesis is the process"))

    assert tutor.graded == []
    assert tutor._pending_stt == "Photosynthesis is the process"

    complete = _tutor(_question(), text=ANSWER)
    asyncio.run(complete._decide_pending(ANSWER))

    assert complete.graded == [(ANSWER, "sarvam")]
    assert complete._pending_stt == ""


def _graded_result(line: str) -> SimpleNamespace:
    return SimpleNamespace(
        stage="collect",
        assistant_text=line,
        complete=False,
        advance=False,
        completion=None,
        meta={"coach_reason": "stalled"},
    )


def test_a_graded_stall_uses_the_same_continuation_as_a_pause(monkeypatch):
    """Grading must not turn an on-track stall into a bare point label."""
    _patch_settings(monkeypatch)
    question = _question()
    heard = "Photosynthesis is the process"
    tutor = _tutor(question, text=heard)

    played = asyncio.run(
        speak_graded_line(
            tutor, question, _graded_result("water"), heard, repeat_attempt=False
        )
    )

    assert played is True
    assert tutor.spoken == [LIT_AFTER_PROCESS]
    assert tutor._coach_steps == {"q1": 1}
    assert [obs["kind"] for obs in tutor._pending_obs] == ["coach"]


def test_graded_and_pause_entry_points_select_identical_text(monkeypatch):
    _patch_settings(monkeypatch)
    question = _question()
    heard = "is a process in which green plants use sunlight"

    pause_tutor = _tutor(question, text=heard)
    assert asyncio.run(pause_tutor._run_pause_nudge_body(heard)) is True

    graded_tutor = _tutor(question, text=heard)
    assert asyncio.run(
        speak_graded_line(
            graded_tutor,
            question,
            _graded_result("carbon dioxide"),
            heard,
            repeat_attempt=False,
        )
    ) is True

    assert pause_tutor.spoken == [LIT_AFTER_SUNLIGHT]
    assert graded_tutor.spoken == [LIT_AFTER_SUNLIGHT]


def test_three_shared_assists_then_practice(monkeypatch):
    """Budget is shared and never resets on newly landed points."""
    _patch_settings(monkeypatch)
    question = _question()
    tutor = _tutor(question)

    heard1 = "Photosynthesis is the process"
    heard2 = heard1 + " in which green plants use sunlight"
    heard3 = heard2 + ", carbon dioxide and water"

    for heard, literal in (
        (heard1, LIT_AFTER_PROCESS),
        (heard2, LIT_AFTER_SUNLIGHT),
        (heard3, LIT_AFTER_WATER),
    ):
        tutor._pending_stt = heard
        assert asyncio.run(tutor._run_pause_nudge_body(heard)) is True
        assert tutor.spoken[-1] == literal
        assistance.bump_child_epoch(tutor)

    assert tutor.spoken == [LIT_AFTER_PROCESS, LIT_AFTER_SUNLIGHT, LIT_AFTER_WATER]
    assert tutor._coach_steps == {"q1": 3}

    # The next assist request at the cap selects no continuation at all.
    heard4 = heard3 + " to make their own food"
    tutor._pending_stt = heard4
    assert asyncio.run(tutor._run_pause_nudge_body(heard4)) is False
    assert tutor.spoken == [LIT_AFTER_PROCESS, LIT_AFTER_SUNLIGHT, LIT_AFTER_WATER]

    # The graded entry point enters practice instead of speaking a bare point.
    played = asyncio.run(
        speak_graded_line(
            tutor, question, _graded_result("glucose"), heard4, repeat_attempt=False
        )
    )
    assert played is True
    reveal = next(p for p in tutor.sent if p["type"] == "answer.reveal")
    assert reveal["mode"] == "say"
    assert reveal["answer"] == ANSWER
    assert reveal["question_id"] == "q1"
    assert reveal["reveal_id"]
    assert tutor.spoken[-1] == ANSWER
    # Read-back has not begun: it waits for correlated playback completion.
    assert tutor._readback_mode is False

    # A stale ack is ignored; the real ack begins read-back exactly once.
    assert asyncio.run(tutor.handle_playback_done("q1", "rev-stale", "ended")) is False
    assert tutor._readback_mode is False
    assert asyncio.run(
        tutor.handle_playback_done("q1", reveal["reveal_id"], "ended")
    ) is True
    assert tutor._readback_mode is True
    assert asyncio.run(
        tutor.handle_playback_done("q1", reveal["reveal_id"], "ended")
    ) is False
    ends = [p for p in tutor.sent if p["type"] == "answer.reveal.end"]
    assert len(ends) == 1
    assert ends[0]["reveal_id"] == reveal["reveal_id"]


SLOT_LINE = "release oxygen."


def _slot_settings(monkeypatch, **overrides) -> SimpleNamespace:
    values = dict(
        pause_nudge_min_words=3,
        pause_nudge_cooldown_s=0.0,
        semantic_grader_timeout_s=0.9,
        slot_correction_enabled=True,
        slot_correction_shadow=False,
        slot_correction_delay_s=0.01,
        slot_correction_max_budget_used=1,
    )
    values.update(overrides)
    settings = SimpleNamespace(**values)
    monkeypatch.setattr(
        "app.tutor.engine.tutor_processor.get_settings", lambda: settings
    )
    monkeypatch.setattr("app.tutor.engine.slot_turn.get_settings", lambda: settings)
    return settings


def _patch_detector(monkeypatch, *, token: str = "oxygen", line: str = SLOT_LINE):
    calls: list[tuple] = []
    correction = SimpleNamespace(
        span=ContinuationSpan(start=23, end=25, text=line),
        line=line,
        bag_token=token,
        sentence_index=1,
    )

    def detect(question, heard, *, language="en", previous_text=""):
        calls.append((question.id, heard, language, previous_text))
        return correction

    monkeypatch.setattr(slot_turn, "detect_slot_correction", detect)
    return calls


def test_slot_fires_on_vad_stop_fast_path_without_waiting_for_deadline(monkeypatch):
    _slot_settings(monkeypatch)
    _patch_detector(monkeypatch)
    heard = "Photosynthesis is the process in which green plants use sunlight"
    tutor = _tutor(_question(), text=heard)

    async def scenario():
        # The turn timer armed at VAD stop must survive a fast-path fire.
        tutor._pending_timer = asyncio.create_task(asyncio.sleep(30))
        slot_turn.schedule_slot_correction(tutor)
        await asyncio.sleep(0.35)  # delay clamped to >= 0.2 s, far under 2 s
        assert not tutor._pending_timer.done()
        tutor._pending_timer.cancel()

    asyncio.run(scenario())

    assert tutor.spoken == [SLOT_LINE]
    assert tutor.graded == []
    assert tutor._pending_stt == heard
    assert tutor._coach_steps == {"q1": 1}
    assert tutor._slot_corrected == {("q1", "oxygen")}
    assert [obs["kind"] for obs in tutor._pending_obs] == ["coach"]
    assert tutor._pending_obs[0]["label"] == "slot_correction"
    assert assistance.is_unchanged_buffer(tutor, heard, "q1")


def test_slot_cancelled_on_genuine_vad_start_before_delay(monkeypatch):
    _slot_settings(monkeypatch)
    _patch_detector(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    async def scenario():
        slot_turn.schedule_slot_correction(tutor)
        tutor._cancel_slot_correction()  # the VAD-start call site's wrapper
        await asyncio.sleep(0.35)

    asyncio.run(scenario())

    assert tutor.spoken == []
    assert tutor._coach_steps == {}
    assert tutor._slot_corrected == set()


def test_slot_budget_gate_allows_one_used_and_blocks_two(monkeypatch):
    _slot_settings(monkeypatch)
    _patch_detector(monkeypatch)
    heard = "Photosynthesis is the process"

    tutor = _tutor(_question(), text=heard)
    tutor._coach_steps = {"q1": 1}
    assert asyncio.run(
        tutor._maybe_fire_slot_correction(heard, source="pause_deadline")
    ) is True
    assert tutor.spoken == [SLOT_LINE]
    assert tutor._coach_steps == {"q1": 2}

    spent = _tutor(_question(), text=heard)
    spent._coach_steps = {"q1": 2}
    assert asyncio.run(
        spent._maybe_fire_slot_correction(heard, source="pause_deadline")
    ) is False
    assert spent.spoken == []
    assert spent._coach_steps == {"q1": 2}


def test_slot_dedup_same_token_and_question_never_refires(monkeypatch):
    _slot_settings(monkeypatch)
    _patch_detector(monkeypatch)
    heard = "Photosynthesis is the process"
    tutor = _tutor(_question(), text=heard)

    async def scenario():
        assert await tutor._maybe_fire_slot_correction(heard, source="pause_deadline")
        assert await (
            tutor._maybe_fire_slot_correction(heard, source="pause_deadline")
        ) is False

    asyncio.run(scenario())

    assert tutor.spoken == [SLOT_LINE]
    assert tutor._coach_steps == {"q1": 1}


def test_slot_suppressed_in_readback_reveal_and_comparison(monkeypatch):
    _slot_settings(monkeypatch)
    _patch_detector(monkeypatch)
    heard = "Photosynthesis is the process"

    readback = _tutor(_question(), text=heard)
    readback._readback_mode = True
    assert asyncio.run(
        readback._maybe_fire_slot_correction(heard, source="pause_deadline")
    ) is False
    assert readback.spoken == []

    revealed = _tutor(_question(), text=heard)
    revealed._pending_reveal = {"reveal_id": "rev-1", "question_id": "q1"}
    assert asyncio.run(
        revealed._maybe_fire_slot_correction(heard, source="pause_deadline")
    ) is False
    assert revealed.spoken == []

    comparison_q = _question()
    comparison_q.kind = "compare"
    compared = _tutor(comparison_q, text=heard)
    assert asyncio.run(
        compared._maybe_fire_slot_correction(heard, source="pause_deadline")
    ) is False
    assert compared.spoken == []


def test_slot_takes_precedence_over_continuation_at_pause_deadline(monkeypatch):
    _slot_settings(monkeypatch)
    _patch_detector(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.spoken == [SLOT_LINE]
    assert LIT_AFTER_PROCESS not in tutor.spoken
    assert tutor.graded == []
    assert tutor._coach_steps == {"q1": 1}


def test_slot_shadow_logs_would_fire_and_spends_nothing(monkeypatch, caplog):
    _slot_settings(monkeypatch, slot_correction_shadow=True)
    _patch_detector(monkeypatch)
    heard = "Photosynthesis is the process"
    tutor = _tutor(_question(), text=heard)

    with caplog.at_level(logging.INFO, logger="app.tutor.engine.slot_turn"):
        fired = asyncio.run(
            tutor._maybe_fire_slot_correction(heard, source="vad_stop")
        )

    assert fired is False
    assert tutor.spoken == []
    assert tutor._coach_steps == {}
    assert tutor._slot_corrected == set()
    assert not assistance.is_unchanged_buffer(tutor, heard, "q1")
    assert "slot_shadow would_fire token='oxygen'" in caplog.text


def test_slot_graded_line_fires_before_continuation_and_skips_trap(monkeypatch):
    _slot_settings(monkeypatch)
    _patch_detector(monkeypatch)
    question = _question()
    heard = "Photosynthesis is the process"

    tutor = _tutor(question, text=heard)
    played = asyncio.run(
        speak_graded_line(
            tutor, question, _graded_result("water"), heard, repeat_attempt=False
        )
    )
    assert played is True
    assert tutor.spoken == [SLOT_LINE]
    assert tutor._coach_steps == {"q1": 1}

    trapped = _tutor(question, text=heard)
    trap_result = _graded_result("water")
    trap_result.trap = {"wrong_claim": "plants release carbon dioxide"}
    trap_result.pending_label = None
    played = asyncio.run(
        speak_graded_line(
            trapped, question, trap_result, heard, repeat_attempt=False
        )
    )
    assert played is True
    # F1 graded twin: a trap result speaks its authored decision line via
    # _emit_line, never the frontier continuation.
    assert trapped.spoken == ["water"]
    assert SLOT_LINE not in trapped.spoken
    assert LIT_AFTER_PROCESS not in trapped.spoken


def test_slot_real_detector_fires_through_processor_wrapper(monkeypatch):
    """Integration with A's detector: omitting "glucose" is one slot."""
    detector_module = pytest.importorskip("app.tutor.pedagogy.slot_correction")
    _slot_settings(monkeypatch)
    question = _question()
    heard = (
        "Photosynthesis is the process in which green plants use sunlight, "
        "carbon dioxide and water to make their own food, which is and "
        "release oxygen."
    )
    expected = detector_module.detect_slot_correction(
        question, heard, language="en", previous_text=""
    )
    assert expected is not None
    assert expected.bag_token == "glucose"

    tutor = _tutor(question, text=heard)
    fired = asyncio.run(
        tutor._maybe_fire_slot_correction(heard, source="pause_deadline")
    )

    assert fired is True
    assert tutor.spoken == [expected.line]
    assert tutor._coach_steps == {"q1": 1}
    assert tutor._slot_corrected == {("q1", "glucose")}

    # Graded path: _graded_turn_text already holds this turn's text by the
    # time speak_graded_line runs; it must not suppress the correction as a
    # repetition of itself.
    graded = _tutor(question, text=heard)
    graded._graded_turn_text = normalize(heard)
    assert asyncio.run(
        graded._maybe_fire_slot_correction(heard, source="graded")
    ) is True
    assert graded.spoken == [expected.line]


# --- F1: pause must grade trap / negated / help fragments -------------------


def test_f1_trap_fragment_at_pause_is_graded_not_continued(monkeypatch):
    _patch_settings(monkeypatch)
    heard = "Plants get their food from the soil and use sunlight"
    tutor = _tutor(seeded_question(), text=heard)

    handled = asyncio.run(tutor._run_pause_nudge_body(heard))

    assert handled is False
    assert tutor.spoken == []
    assert tutor._coach_steps == {}


def test_f1_negated_fragment_at_pause_is_graded_not_continued(monkeypatch):
    _patch_settings(monkeypatch)
    heard = "Plants do not use sunlight"
    tutor = _tutor(seeded_question(), text=heard)

    handled = asyncio.run(tutor._run_pause_nudge_body(heard))

    assert handled is False
    assert tutor.spoken == []
    assert tutor._coach_steps == {}


def test_f1_help_clause_at_pause_is_graded_not_continued(monkeypatch):
    _patch_settings(monkeypatch)
    heard = "I don't know, photosynthesis is the process"
    tutor = _tutor(seeded_question(), text=heard)

    handled = asyncio.run(tutor._run_pause_nudge_body(heard))

    assert handled is False
    assert tutor.spoken == []
    assert tutor._coach_steps == {}


def test_f1_graded_trap_result_speaks_correction_not_continuation(monkeypatch):
    _patch_settings(monkeypatch)
    question = seeded_question()
    heard = "Plants get their food from the soil and use sunlight"
    result = evaluate_answer(question, heard, landed=[], stage="collect", attempts=0)
    assert result.trap is not None
    tutor = _tutor(question, text=heard)

    played = asyncio.run(
        speak_graded_line(tutor, question, result, heard, repeat_attempt=False)
    )

    assert played is True
    assert tutor.spoken == [result.assistant_text]
    assert tutor.spoken != ["use sunlight, carbon dioxide"]


def test_f1_graded_negated_result_speaks_recast_not_continuation(monkeypatch):
    _patch_settings(monkeypatch)
    question = seeded_question()
    heard = "Plants do not use sunlight"
    result = evaluate_answer(question, heard, landed=[], stage="collect", attempts=0)
    assert result.pending_label == "uses sunlight"
    tutor = _tutor(question, text=heard)

    played = asyncio.run(
        speak_graded_line(tutor, question, result, heard, repeat_attempt=False)
    )

    assert played is True
    assert tutor.spoken == ["Sunlight."]
    assert "use sunlight, carbon dioxide" not in tutor.spoken


# --- F2: thinking fragments are retained, not graded ------------------------


def test_f2_thinking_fragment_at_pause_is_retained_without_grading(monkeypatch):
    _patch_settings(monkeypatch)
    heard = "I am still thinking"
    tutor = _tutor(_question(), text=heard)
    armed: list[bool] = []
    tutor._arm_idle_after_silence = lambda: armed.append(True)  # type: ignore[method-assign]

    handled = asyncio.run(tutor._run_pause_nudge_body(heard))

    assert handled is True
    assert tutor.spoken == []
    assert tutor.graded == []
    assert tutor._coach_steps == {}
    assert tutor._pending_stt == heard
    assert assistance.is_unchanged_buffer(tutor, heard, tutor.questions[0].id)
    assert armed == [True]


def test_f2_matched_one_word_answer_at_pause_is_not_a_thinking_fragment(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(seeded_question(), text="oxygen")

    handled = asyncio.run(tutor._run_pause_nudge_body("oxygen"))

    assert handled is False
    assert tutor.spoken == []


def test_f2_on_frontier_fragment_at_pause_is_not_a_thinking_fragment(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(seeded_question(), text="green plants")

    handled = asyncio.run(tutor._run_pause_nudge_body("green plants"))

    assert handled is False
    assert tutor.spoken == []


@pytest.mark.parametrize(
    "heard",
    ["stop", "next question", "I don't know"],
)
def test_f2_stop_next_help_at_pause_are_not_thinking_fragments(monkeypatch, heard):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text=heard)

    handled = asyncio.run(tutor._run_pause_nudge_body(heard))

    assert handled is False
    assert tutor.spoken == []
    assert tutor._buffer_fingerprint is None
    assert not assistance.is_unchanged_buffer(tutor, heard, "q1")


def test_f2_thinking_then_answer_grades_the_merged_turn_once(monkeypatch):
    _patch_settings(monkeypatch)
    thinking = "I am still thinking"
    tutor = _tutor(_question(), text=thinking)
    tutor._arm_idle_after_silence = lambda: None  # type: ignore[method-assign]

    asyncio.run(tutor._decide_pending(thinking))
    assert tutor.graded == []
    assert tutor._pending_stt == thinking

    # New speech bumps the epoch and appends the real answer.
    assistance.bump_child_epoch(tutor)
    merged = merge_transcript(thinking, ANSWER)
    tutor._pending_stt = merged
    asyncio.run(tutor._decide_pending(merged))

    assert tutor.graded == [(merged, "sarvam")]
    assert tutor._pending_stt == ""


# --- F5: VAD gate must not fire when every point already matched ------------


def test_f5_vad_gate_blocks_slot_when_all_points_matched(monkeypatch):
    _slot_settings(monkeypatch)
    calls = _patch_detector(monkeypatch)
    question = seeded_question()
    heard = (
        "Photosynthesis is the process where plants use sunlight, "
        "carbon dioxide and water to make their own food, which is glucose, "
        "and release oxygen."
    )
    tutor = _tutor(question, text=heard)

    fired = asyncio.run(tutor._maybe_fire_slot_correction(heard, source="vad_stop"))

    assert fired is False
    assert calls == []
    assert tutor.spoken == []
    assert tutor._coach_steps == {}


# --- F6: graded comparison speaks the decision line --------------------------


def test_f6_graded_comparison_speaks_decision_line_not_continuation(monkeypatch):
    _patch_settings(monkeypatch)
    question = _question()
    question.kind = "compare"
    heard = "Photosynthesis is the process"
    tutor = _tutor(question, text=heard)

    played = asyncio.run(
        speak_graded_line(
            tutor,
            question,
            _graded_result("What is photosynthesis?"),
            heard,
            repeat_attempt=False,
        )
    )

    assert played is True
    assert tutor.spoken == ["What is photosynthesis?"]
    assert LIT_AFTER_PROCESS not in tutor.spoken


# --- Held (paused) input state: nothing grades, no timer fires -------------


def test_paused_input_state_clears_pending_and_cancels_timers():
    tutor = _tutor(_question(), text="Photosynthesis is the process")
    tutor._input_state = "ready"
    tutor._last_interim = "Photosynthesis is the process"
    cancelled: list[str] = []
    tutor._cancel_idle = lambda: cancelled.append("idle")
    tutor._cancel_pause_nudge = lambda: cancelled.append("nudge")
    tutor._cancel_pending_timer = lambda: cancelled.append("pending")

    set_input_state(tutor, "paused")

    assert tutor._input_state == "paused"
    assert tutor._pending_stt == ""
    assert tutor._last_interim == ""
    assert cancelled == ["idle", "nudge", "pending"]


def test_leaving_paused_mid_readback_rearms_the_cap():
    tutor = _tutor(_question())
    tutor._input_state = "paused"
    tutor._readback_mode = True
    armed: list[bool] = []
    tutor._arm_readback_cap = lambda *args, **kwargs: armed.append(True)

    set_input_state(tutor, "ready")

    assert armed == [True]


def test_readback_cap_does_not_fire_while_paused():
    tutor = _tutor(_question())
    tutor._input_state = "paused"
    tutor._readback_mode = True

    asyncio.run(tutor._readback_cap_after(0))

    assert tutor._readback_mode is True
    assert tutor.spoken == []


def test_readback_cap_does_not_fire_after_finalize():
    tutor = _tutor(_question())
    tutor.finished = True
    tutor._readback_mode = True

    asyncio.run(tutor._readback_cap_after(0))

    assert tutor.spoken == []


def test_transcription_while_paused_is_dropped_not_graded():
    from pipecat.frames.frames import TranscriptionFrame
    from pipecat.processors.frame_processor import FrameDirection

    tutor = _tutor(_question(), text="")
    # The bare harness has no pipeline setup; stub the observer off so the
    # base-class frame hook is a no-op and only the tutor guard is exercised.
    tutor._setup = SimpleNamespace(observer=None)
    tutor._input_state = "paused"

    asyncio.run(
        tutor.process_frame(
            TranscriptionFrame(
                text="Photosynthesis is the process in which green plants",
                user_id="sarvam",
                timestamp=0.0,
            ),
            FrameDirection.DOWNSTREAM,
        )
    )

    assert tutor._pending_stt == ""
    assert tutor.graded == []
    assert tutor.spoken == []


def test_already_said_span_falls_through_to_missing_point_cue(monkeypatch):
    # Regression (13 Dec audit): when the continuation span was already
    # spoken (pause nudge), the graded turn must speak decide()'s
    # missing-point cue instead of stranding the child in silence.
    _patch_settings(monkeypatch)
    question = _question()
    heard = "Photosynthesis is the process in which green plants use sunlight"
    tutor = _tutor(question, text=heard)
    tutor._said_lines = {normalize(LIT_AFTER_SUNLIGHT)}

    played = asyncio.run(
        speak_graded_line(
            tutor,
            question,
            _graded_result("Make their own food."),
            heard,
            repeat_attempt=False,
        )
    )

    assert played is True
    assert tutor.spoken == ["Make their own food."]
