"""Product contract for the conversation, independent of the UI.

These tests describe what the tutor must do. They are allowed to fail until
the product is fixed; do not weaken them to match current behaviour.
"""

from __future__ import annotations

import asyncio
from types import MethodType, SimpleNamespace

import pytest
from factories import seeded_question

from app.database_models import QuestionProgress
from app.seed import HINDI_QUESTIONS, MARATHI_QUESTIONS, QUESTIONS
from app.tutor.engine.tutor_processor import TutorProcessor
from app.tutor.pedagogy.comparison import ComparisonCorrection
from app.tutor.pedagogy.grading import evaluate_answer, find_trap
from app.tutor.session.session_writer import SessionWriter

EN = [(data, "en") for data in QUESTIONS]
HI = [(data, "hi") for data in HINDI_QUESTIONS]
MR = [(data, "mr") for data in MARATHI_QUESTIONS]
ALL = [*EN, *HI, *MR]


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
        seeded_question(data=data),
        data["expected_answer"],
        landed=[],
        stage="collect",
        attempts=0,
        language=language,
    )

    assert result.trap is None, (data["id"], result.trap)
    assert result.missing == [], (data["id"], result.missing)
    # A completed collect flow within budget succeeds outright: the tutor
    # shows the answer once and advances, with no re-ask.
    assert result.stage == "complete", (data["id"], result.stage)
    assert result.complete is True, (data["id"], result.complete)
    assert result.completion is not None, data["id"]
    assert result.completion.reason == "complete", (data["id"], result.completion.reason)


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
            seeded_question(data=data),
            spoken,
            landed=[],
            stage="collect",
            attempts=0,
            language=language,
        )
        assert result.trap is None, (data["id"], spoken, result.trap)


def _handler_tutor(data: dict, language: str = "en") -> TutorProcessor:
    """A TutorProcessor with the real grader, but no Pipecat pipeline."""
    question = seeded_question(data=data)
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
    tutor._child_speech_epoch = 0
    tutor._buffer_fingerprint = None
    tutor._pending_reveal = None
    tutor._completed_reveal_ids = set()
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
    # _close_and_advance runs inside _run_db(lambda: ...) so it stays sync.
    tutor._close_and_advance = lambda *args, **kwargs: None  # type: ignore[method-assign]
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
    # Clean complete within budget: one show reveal (tutor reads the answer
    # with underline, advance on ack) and no re-asked prompt.
    reveal = next(m for m in tutor.sent if m["type"] == "answer.reveal")
    assert reveal["mode"] == "show"
    assert reveal["answer"] == data["expected_answer"]
    assert reveal["question_id"] == "q-chlorophyll"
    assert reveal["reveal_id"]
    assert tutor.spoken == [data["expected_answer"]]
    assert "not food" not in tutor.spoken[0].lower()


PRIMARY_POINT = "primary industry obtains a product directly from nature"
SECONDARY_POINT = "secondary industry takes that product and makes something new"


def _comparison_question() -> SimpleNamespace:
    return SimpleNamespace(
        id="q-compare-pause",
        kind="compare",
        prompt="Distinguish between primary and secondary industry.",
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
    tutor._child_speech_epoch = 0
    tutor._buffer_fingerprint = None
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

    async def speak(
        text: str,
        *,
        echo_reference: bool = True,
        pause_s: float = 0.0,
        repeatable: bool = False,
    ):
        tutor.spoken.append((text, echo_reference))

    async def run_db(work):
        return work()

    tutor.speak = speak  # type: ignore[method-assign]
    tutor._run_db = run_db  # type: ignore[method-assign]
    return tutor


class _PauseSettings:
    pause_nudge_min_words = 3
    pause_nudge_cooldown_s = 0.0
    semantic_grader_timeout_s = 0.9


def test_a_comparison_pause_speaks_only_a_wrong_point_correction(monkeypatch):
    tutor = _comparison_tutor()
    correction = "Careful — taking it from nature is primary industry, not secondary."

    async def fake_check(question, text, **kwargs):
        return ComparisonCorrection(
            action="correct", point=PRIMARY_POINT, say=correction
        )

    monkeypatch.setattr(
        "app.tutor.engine.tutor_processor.check_comparison_mistake", fake_check
    )
    monkeypatch.setattr(
        "app.tutor.engine.tutor_processor.get_settings", lambda: _PauseSettings()
    )

    asyncio.run(TutorProcessor._run_pause_nudge_body(tutor, "every day."))

    assert tutor.spoken == [(correction, False)]
    assert [obs["kind"] for obs in tutor._pending_obs] == ["pause"]
    assert tutor._pending_obs[0]["note"] == correction


def test_a_comparison_pause_stays_silent_when_the_child_is_on_track(monkeypatch):
    tutor = _comparison_tutor()

    async def fake_check(question, text, **kwargs):
        return None

    monkeypatch.setattr(
        "app.tutor.engine.tutor_processor.check_comparison_mistake", fake_check
    )
    monkeypatch.setattr(
        "app.tutor.engine.tutor_processor.get_settings", lambda: _PauseSettings()
    )

    asyncio.run(TutorProcessor._run_pause_nudge_body(tutor, "every day."))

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
        "app.tutor.engine.tutor_processor.check_comparison_mistake", fake_check
    )
    monkeypatch.setattr(
        "app.tutor.engine.tutor_processor.get_settings", lambda: _PauseSettings()
    )

    async def run() -> None:
        # handle_student_text() holds this lock for the whole grade. The pause
        # coach woke after the Deepgram final was already confirmed, so it must
        # see the grade rather than speak a correction the verdict will contradict.
        async with tutor.lock:
            await TutorProcessor._run_pause_nudge_body(tutor, "every day.")

    asyncio.run(run())

    assert tutor.spoken == []
    assert tutor._pending_obs == []


def test_reconnect_assist_count_includes_coach_pause_and_legacy_hint():
    """Legacy hint rows still count on reload; landed rows never reset it."""
    writer = object.__new__(SessionWriter)
    writer.session = SimpleNamespace(id="ses-test")
    rows = [
        SimpleNamespace(question_id="q1", kind="coach"),
        SimpleNamespace(question_id="q1", kind="landed"),
        SimpleNamespace(question_id="q1", kind="pause"),
        SimpleNamespace(question_id="q1", kind="hint"),
        SimpleNamespace(question_id="q2", kind="landed"),
        SimpleNamespace(question_id="q2", kind="coach"),
        SimpleNamespace(question_id=None, kind="coach"),
    ]

    class _Result:
        def all(self):
            return rows

    class _DB:
        def scalars(self, _stmt):
            return _Result()

    writer.db = _DB()
    assert writer._load_coach_steps() == {"q1": 3, "q2": 1}


def test_flush_unlinks_questions_deleted_mid_lesson():
    """Buffered turns for a question removed mid-lesson flush unlinked."""
    from app.database import SessionLocal

    writer = object.__new__(SessionWriter)
    pending = [
        {"question_id": "q-photosynthesis"},
        {"question_id": "q-deleted-mid-lesson-test"},
        {"question_id": None},
    ]
    with SessionLocal() as db:
        writer.db = db
        writer._unlink_missing_questions(pending)
    assert pending[0]["question_id"] == "q-photosynthesis"
    assert pending[1]["question_id"] is None
    assert pending[2]["question_id"] is None


def test_complete_stage_round_trips_through_progress(monkeypatch):
    """A collect completion persists stage='complete' for reconnect resume."""
    data = next(q for q in QUESTIONS if q["id"] == "q-photosynthesis")
    question = seeded_question(data=data)
    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    tutor = _handler_tutor(data)
    progress = tutor.progress[question.id]
    confirm_result = SimpleNamespace(
        stage="complete",
        landed=labels[:2],
        missing=labels[2:],
        chunk_states={label: "correct" for label in labels[:2]},
        trap=None,
        assistant_text=question.prompt,
        meta={
            "attempts": 1,
            "coach_step": 99,
            "chunk_states": {label: "correct" for label in labels[:2]},
            "correction_tries": {},
        },
    )

    def fake_evaluate(*args, **kwargs):
        return confirm_result

    monkeypatch.setattr(
        "app.tutor.session.session_writer.evaluate_answer", fake_evaluate
    )

    TutorProcessor._apply_student_turn(
        tutor, question, progress, "some answer", "typed"
    )

    assert progress.stage == "complete"
    assert progress.landed_labels == labels[:2]
    # Grading's rung number never overwrites the emitted-assist count.
    assert tutor._coach_steps == {question.id: 0}


def test_provider_final_waits_for_the_turn_deadline(monkeypatch):
    """A provider final must not commit before its tail segment can land."""
    from app.tutor.engine import input_state

    tutor = _handler_tutor(QUESTIONS[0])
    tutor._vad_speaking = False
    tutor._pending_stt = "Plants use sunlight"
    tutor._last_interim = ""
    calls: list[str] = []

    def arm(_tutor) -> None:
        calls.append("arm")

    async def commit() -> None:
        calls.append("commit")

    monkeypatch.setattr(input_state, "arm_final_settle", arm)
    tutor._commit_pending_stt = commit
    asyncio.run(
        input_state.accumulate_provider_final(
            tutor,
            "and water",
            is_final=True,
            speech_final=True,
            from_finalize=False,
        )
    )

    assert "and water" in tutor._pending_stt
    assert calls == ["arm"]


def test_non_final_segment_keeps_the_pause_deadline(monkeypatch):
    """A phrase boundary is not a turn end; do not shorten the pause."""
    from app.tutor.engine import input_state

    tutor = _handler_tutor(QUESTIONS[0])
    tutor._vad_speaking = False
    tutor._pending_stt = "Plants use"
    tutor._last_interim = ""
    tutor._pending_speech_final = False
    calls: list[str] = []

    def short(_tutor) -> None:
        calls.append("short")

    def long() -> None:
        calls.append("long")

    monkeypatch.setattr(input_state, "arm_final_settle", short)
    tutor._arm_confirmation_after_final = long
    asyncio.run(
        input_state.accumulate_provider_final(
            tutor,
            "sunlight",
            is_final=False,
            speech_final=False,
            from_finalize=False,
        )
    )

    assert calls == ["long"]
    assert tutor._pending_speech_final is False


def test_idle_coach_waits_for_ready_input():
    """Typing or an unresolved mic prompt is not a thinking pause."""
    from app.tutor.engine import input_state

    tutor = _handler_tutor(QUESTIONS[0])
    tutor.idle_coach_s = 30
    tutor._asked_first = True
    tutor._advance_after_reveal = None
    tutor._pending_stt = ""
    tutor._last_interim = ""

    async def run() -> None:
        input_state.set_input_state(tutor, "typing")
        assert tutor._idle_timer is None
        input_state.set_input_state(tutor, "opening")
        assert tutor._idle_timer is None
        input_state.set_input_state(tutor, "ready")
        assert tutor._idle_timer is not None
        tutor._idle_timer.cancel()
        tutor._idle_timer = None

    asyncio.run(run())

