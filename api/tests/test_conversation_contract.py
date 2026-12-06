"""Product contract for the conversation, independent of the UI.

These tests describe what the tutor must do. They are allowed to fail until
the product is fixed; do not weaken them to match current behaviour.
"""

from __future__ import annotations

import asyncio
from types import MethodType, SimpleNamespace

import pytest

from app.models import QuestionProgress
from app.seed import HINDI_QUESTIONS, MARATHI_QUESTIONS, QUESTIONS
from app.services.comparison_coach import ComparisonCorrection
from app.services.dialogue import chunk_labels, evaluate_answer, find_trap
from app.services.pipecat_tutor import TutorProcessor

EN = [(data, "en") for data in QUESTIONS]
HI = [(data, "hi") for data in HINDI_QUESTIONS]
MR = [(data, "mr") for data in MARATHI_QUESTIONS]
ALL = [*EN, *HI, *MR]


def _question(data: dict) -> SimpleNamespace:
    return SimpleNamespace(
        id=data["id"],
        prompt=data["prompt"],
        prompt_hi=data.get("prompt_hi"),
        prompt_hinglish=data.get("prompt_hinglish"),
        prompt_mr=data.get("prompt_mr"),
        hint=data["hint"],
        hint_hi=data.get("hint_hi"),
        hint_hinglish=data.get("hint_hinglish"),
        hint_mr=data.get("hint_mr"),
        follow_up=data.get("follow_up"),
        expected_answer=data["expected_answer"],
        recall_chunks=data["recall_chunks"],
        traps=data.get("traps", []),
    )


def _id(item) -> str:
    data, language = item
    return f"{data['id']}-{language}"


@pytest.mark.parametrize("item", ALL, ids=_id)
def test_the_model_answer_never_trips_a_misconception(item):
    """A correct recitation must never be corrected as a misconception.

    This is the regression from the 6 Dec session: the chlorophyll model
    answer contains both "chlorophyll" and "food", and the old bag-of-words
    trap matcher treated that as "chlorophyll is food".
    """
    data, language = item
    result = evaluate_answer(
        _question(data),
        data["expected_answer"],
        landed=[],
        stage="collect",
        attempts=0,
        language=language,
    )

    assert result.trap is None, (data["id"], result.trap)
    assert result.missing == [], (data["id"], result.missing)
    assert result.stage in {"followup", "complete"}, (data["id"], result.stage)


@pytest.mark.parametrize("item", ALL, ids=_id)
def test_a_correct_answer_credits_every_point(item):
    data, language = item
    result = evaluate_answer(
        _question(data),
        data["expected_answer"],
        landed=[],
        stage="collect",
        attempts=0,
        language=language,
    )

    assert set(result.landed) == set(chunk_labels(_question(data))), data["id"]


@pytest.mark.parametrize("item", ALL, ids=_id)
def test_each_trap_still_fires_on_its_own_wrong_claim(item):
    data, _language = item
    for trap in data.get("traps", []):
        assert find_trap([trap], trap["wrong_claim"]) is not None, (
            data["id"],
            trap["wrong_claim"],
        )


@pytest.mark.parametrize("item", ALL, ids=_id)
def test_a_correct_partial_does_not_trip_a_trap(item):
    """Naming one correct key point is not a misconception."""
    data, language = item
    for chunk in data["recall_chunks"]:
        spoken = str(chunk.get("spoken") or "").strip()
        if not spoken:
            continue
        result = evaluate_answer(
            _question(data),
            spoken,
            landed=[],
            stage="collect",
            attempts=0,
            language=language,
        )
        assert result.trap is None, (data["id"], spoken, result.trap)


def _handler_tutor(data: dict, language: str = "en") -> TutorProcessor:
    """A TutorProcessor with the real grader, but no Pipecat pipeline."""
    question = _question(data)
    tutor = object.__new__(TutorProcessor)
    tutor._readback_mode = False
    tutor._readback_text = ""
    tutor._readback_target = ""
    tutor._awaiting_echo = False
    tutor._echo_reference = ""
    tutor._assistant_speaking = False
    tutor._assistant_stopped_at = 0.0
    tutor.finished = False
    tutor.session = SimpleNamespace(id="ses-test", status="active", language=language)
    tutor.sent = []
    tutor.spoken = []
    tutor.questions = [question]
    tutor.index = 0
    tutor.lock = asyncio.Lock()
    tutor.progress = {
        question.id: QuestionProgress(
            id="prg-test",
            session_id="ses-test",
            question_id=question.id,
            stage="collect",
            attempts=0,
            landed_labels=[],
            missing_labels=[chunk["label"] for chunk in question.recall_chunks],
            complete=False,
        )
    }
    tutor._pending_turns = []
    tutor._pending_obs = []
    tutor._graded_turn_text = ""
    tutor._graded_turn_at = 0.0
    tutor._coach_task = None
    tutor._idle_timer = None
    tutor._playback_task = None
    tutor._reveal_task = None
    tutor._pending_timer = None
    tutor._grade_epoch = 0
    tutor._pending_stt = ""
    tutor._last_interim = ""
    tutor._coach_steps = {question.id: 0}
    tutor._said_lines = set()
    tutor._last_coach_line = ""
    tutor._pause_nudge_at = 0.0
    tutor._nudge_key = None
    tutor._nudge_at = 0.0
    tutor._last_student_text = ""
    tutor._vad_speaking = False
    tutor._speech_epoch = 0
    tutor._last_assistant_text = ""

    async def send(payload: dict) -> None:
        tutor.sent.append(payload)

    async def speak(text: str, **kwargs) -> None:
        tutor.spoken.append(text)

    async def run_db(work):
        return work()

    async def noop(*args, **kwargs) -> None:
        return None

    tutor.send = send  # type: ignore[method-assign]
    tutor.speak = speak  # type: ignore[method-assign]
    tutor._run_db = run_db  # type: ignore[method-assign]
    tutor._apply_student_turn = MethodType(  # type: ignore[method-assign]
        TutorProcessor._apply_student_turn, tutor
    )
    tutor._start_readback = noop  # type: ignore[method-assign]
    tutor._close_and_advance = noop  # type: ignore[method-assign]
    tutor._advance = noop  # type: ignore[method-assign]
    return tutor


def test_the_live_handler_does_not_emit_a_trap_for_the_model_answer():
    """The production handler, not just evaluate_answer(), must stay clean."""
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    tutor = _handler_tutor(data)

    asyncio.run(
        TutorProcessor.handle_student_text(
            tutor, data["expected_answer"], source="typed"
        )
    )

    types = [message["type"] for message in tutor.sent]
    assert "trap" not in types, types
    assert "answer.reveal" in types, types
    assert tutor.spoken, "the model answer must be spoken for the read-along"
    assert "not food" not in tutor.spoken[0].lower()


PRIMARY_POINT = "primary industry obtains a product directly from nature"
SECONDARY_POINT = "secondary industry takes that product and makes something new"


def _comparison_question() -> SimpleNamespace:
    return SimpleNamespace(
        id="q-compare-pause",
        kind="compare",
        prompt="Distinguish between primary and secondary industry.",
        hint="",
        hint_hi=None,
        hint_hinglish=None,
        hint_mr=None,
        follow_up=None,
        expected_answer=(
            "Primary industry obtains a product directly from nature. "
            "Secondary industry takes that product and makes something new."
        ),
        recall_chunks=[
            {
                "label": PRIMARY_POINT,
                "accepts": [],
                "spoken": PRIMARY_POINT,
                "group": "Primary industry",
                "side": "left",
                "pair": 1,
            },
            {
                "label": SECONDARY_POINT,
                "accepts": [],
                "spoken": SECONDARY_POINT,
                "group": "Secondary industry",
                "side": "right",
                "pair": 1,
            },
        ],
        traps=[],
    )


def _comparison_tutor() -> TutorProcessor:
    """A comparison question, one long pause, and the real pause-coach body."""
    question = _comparison_question()
    tutor = object.__new__(TutorProcessor)
    tutor.finished = False
    tutor.session = SimpleNamespace(id="ses-test", status="active", language="en")
    tutor.questions = [question]
    tutor.index = 0
    tutor.progress = {
        question.id: SimpleNamespace(
            stage="collect",
            attempts=1,
            landed_labels=[],
            missing_labels=[PRIMARY_POINT, SECONDARY_POINT],
            complete=False,
        )
    }
    tutor._coach_question_id = question.id
    tutor._coach_steps = {question.id: 0}
    tutor._coach_task = None
    tutor._last_coach_at = 0.0
    tutor._last_coach_line = ""
    tutor._said_lines = set()
    tutor._nudge_key = None
    tutor._nudge_at = 0.0
    tutor._pending_stt = ""
    tutor._last_interim = (
        "Secondary industry gets its materials straight from nature every day."
    )
    tutor._last_interim_at = 0.0
    tutor._vad_speaking = False
    tutor._assistant_speaking = False
    tutor._pending_timer = None
    tutor._pending_obs = []
    tutor._pause_nudge_at = 0.0
    tutor.lock = asyncio.Lock()
    tutor.spoken = []

    async def speak(text: str, *, echo_reference: bool = True, pause_s: float = 0.0):
        tutor.spoken.append((text, echo_reference))

    async def run_db(work):
        return work()

    tutor.speak = speak  # type: ignore[method-assign]
    tutor._run_db = run_db  # type: ignore[method-assign]
    return tutor


class _PauseSettings:
    pause_nudge_s = 0.01
    live_coach_cooldown_s = 0.0
    semantic_grader_timeout_s = 0.9


def test_a_comparison_pause_speaks_only_a_wrong_point_correction(monkeypatch):
    tutor = _comparison_tutor()
    correction = "Careful — taking it from nature is primary industry, not secondary."

    async def fake_check(question, text, **kwargs):
        return ComparisonCorrection(
            action="correct", point=PRIMARY_POINT, say=correction
        )

    async def no_coverage(*args, **kwargs):
        raise AssertionError("a comparison pause must not also call check_coverage")

    monkeypatch.setattr(
        "app.services.pipecat_tutor.check_comparison_mistake", fake_check
    )
    monkeypatch.setattr("app.services.pipecat_tutor.check_coverage", no_coverage)
    monkeypatch.setattr(
        "app.services.pipecat_tutor.get_settings", lambda: _PauseSettings()
    )

    asyncio.run(TutorProcessor._run_live_coach_body(tutor, "every day."))

    assert tutor.spoken == [(correction, False)]
    assert [obs["kind"] for obs in tutor._pending_obs] == ["pause"]
    assert tutor._pending_obs[0]["note"] == correction


def test_a_comparison_pause_stays_silent_when_the_child_is_on_track(monkeypatch):
    tutor = _comparison_tutor()

    async def fake_check(question, text, **kwargs):
        return None

    async def no_coverage(*args, **kwargs):
        raise AssertionError("a comparison pause must not also call check_coverage")

    monkeypatch.setattr(
        "app.services.pipecat_tutor.check_comparison_mistake", fake_check
    )
    monkeypatch.setattr("app.services.pipecat_tutor.check_coverage", no_coverage)
    monkeypatch.setattr(
        "app.services.pipecat_tutor.get_settings", lambda: _PauseSettings()
    )

    asyncio.run(TutorProcessor._run_live_coach_body(tutor, "every day."))

    # Missing points are not wrong: the deterministic "what about X" nudge must
    # not run while the child is still giving the comparison.
    assert tutor.spoken == []
    assert tutor._pending_obs == []


def test_a_pause_correction_stays_silent_while_a_grade_is_in_flight(monkeypatch):
    """The turn already has a verdict; a late nudge must not land on top of it."""
    tutor = _comparison_tutor()
    correction = "Careful — taking it from nature is primary industry, not secondary."

    async def fake_check(question, text, **kwargs):
        return ComparisonCorrection(
            action="correct", point=PRIMARY_POINT, say=correction
        )

    monkeypatch.setattr(
        "app.services.pipecat_tutor.check_comparison_mistake", fake_check
    )
    monkeypatch.setattr(
        "app.services.pipecat_tutor.get_settings", lambda: _PauseSettings()
    )

    async def run() -> None:
        # handle_student_text() holds this lock for the whole grade. The pause
        # coach woke after the Deepgram final was already confirmed, so it must
        # see the grade rather than speak a hint the verdict will contradict.
        async with tutor.lock:
            await TutorProcessor._run_live_coach_body(tutor, "every day.")

    asyncio.run(run())

    assert tutor.spoken == []
    assert tutor._pending_obs == []

