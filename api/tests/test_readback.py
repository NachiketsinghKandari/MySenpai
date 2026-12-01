from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from app.models import QuestionProgress
from app.seed import HINDI_QUESTIONS, MARATHI_QUESTIONS
from app.services.pipecat_tutor import TutorProcessor


def _tutor() -> TutorProcessor:
    tutor = object.__new__(TutorProcessor)
    tutor._readback_mode = False
    tutor._readback_text = ""
    tutor._awaiting_echo = False
    tutor._echo_reference = "old line"
    tutor._assistant_speaking = False
    tutor._assistant_stopped_at = 0.0
    tutor.finished = False
    tutor.session = SimpleNamespace(status="active", language="en")
    tutor.sent = []
    tutor.spoken = []

    async def send(payload: dict) -> None:
        tutor.sent.append(payload)

    async def speak(text: str, *, echo_reference: bool = True) -> None:
        tutor.spoken.append((text, echo_reference))

    tutor.send = send  # type: ignore[method-assign]
    tutor.speak = speak  # type: ignore[method-assign]
    return tutor


def _question(answer: str = "Plants make food."):
    return SimpleNamespace(
        id="q1",
        expected_answer=answer,
        recall_chunks=[{"label": "plants make food", "spoken": "plants make food"}],
    )


def test_readback_models_the_whole_answer_and_waits():
    tutor = _tutor()
    started = asyncio.run(tutor._start_readback(_question(), SimpleNamespace()))

    assert started is True
    assert tutor._readback_mode is True
    assert tutor._awaiting_echo is True
    assert tutor.spoken == [("Plants make food.", False)]
    reveal = tutor.sent[0]
    assert reveal["type"] == "answer.reveal"
    assert reveal["mode"] == "say"
    assert reveal["answer"] == "Plants make food."
    # The answer is the thing the child repeats, so it must not stay armed as
    # the echo guard that drops their voice.
    assert tutor._echo_reference == ""


def test_readback_without_a_written_answer_falls_back():
    tutor = _tutor()
    started = asyncio.run(tutor._start_readback(_question(""), SimpleNamespace()))

    assert started is False
    assert tutor._readback_mode is False
    assert tutor.sent == []
    assert tutor.spoken == []


def test_readback_keeps_every_segment_the_child_says():
    tutor = _tutor()
    tutor._readback_mode = True

    asyncio.run(
        tutor.handle_student_text(
            "Photosynthesis is the process", source="deepgram"
        )
    )
    asyncio.run(
        tutor.handle_student_text(
            "in which green plants use sunlight", source="deepgram"
        )
    )

    assert tutor._readback_text == (
        "Photosynthesis is the process in which green plants use sunlight"
    )
    assert tutor.sent[-1] == {
        "type": "readback.result",
        "text": "Photosynthesis is the process in which green plants use sunlight",
    }


def test_stop_request_ends_the_session_instead_of_grading():
    tutor = _tutor()
    tutor.finalize_called = False

    async def finalize() -> None:
        tutor.finalize_called = True

    tutor.finalize = finalize  # type: ignore[method-assign]

    asyncio.run(tutor.handle_student_text("Can we stop?", source="deepgram"))

    assert tutor.finalize_called is True
    assert tutor.spoken == [("Okay. Let's stop here.", False)]
    assert tutor.sent[0] == {
        "type": "transcript.final",
        "text": "Can we stop?",
        "source": "deepgram",
    }


def test_a_single_interruption_word_cuts_tara_off_but_her_echo_does_not():
    tutor = _tutor()
    tutor._echo_reference = "Photosynthesis is the process"

    assert tutor._short_barge("wait") is True
    assert tutor._short_barge("stop") is True
    assert tutor._short_barge("photosynthesis") is False
    assert tutor._short_barge("wait please") is False

    tutor._echo_reference = "Okay. Let's stop here."
    assert tutor._short_barge("stop") is False


def test_readback_ignores_text_while_senpai_is_speaking():
    tutor = _tutor()
    tutor._readback_mode = True
    tutor._assistant_speaking = True

    asyncio.run(tutor.handle_student_text("plants make food", source="deepgram"))

    assert tutor._readback_text == ""
    assert tutor.sent == []


def _seeded_question(language: str):
    """A production Hindi/Marathi question, chunks and all."""
    source = HINDI_QUESTIONS if language == "hi" else MARATHI_QUESTIONS
    data = source[0]
    return SimpleNamespace(
        id=data["id"],
        expected_answer=data["expected_answer"],
        recall_chunks=data["recall_chunks"],
        follow_up=data.get("follow_up"),
    )


def _readback_harness(language: str):
    tutor = _tutor()
    question = _seeded_question(language)
    progress = QuestionProgress(
        id="prg-test",
        session_id="ses-test",
        question_id=question.id,
        stage="retell",
        attempts=1,
        landed_labels=[],
        missing_labels=[],
        complete=False,
    )
    tutor.session = SimpleNamespace(
        id="ses-test", status="active", language=language
    )
    tutor.index = 0
    tutor.questions = [question]
    tutor.progress = {question.id: progress}
    tutor.lock = asyncio.Lock()
    tutor._pending_turns = []
    tutor._pending_obs = []
    tutor._graded_turn_text = ""
    tutor._graded_turn_at = 0.0
    closed: list[bool] = []

    def close_and_advance(q, p, *, complete):
        closed.append(complete)

    async def advance(*args, **kwargs):
        return None

    tutor._close_and_advance = close_and_advance  # type: ignore[method-assign]
    tutor._advance = advance  # type: ignore[method-assign]
    return tutor, question, progress, closed


@pytest.mark.parametrize("language", ["hi", "mr"])
def test_seeded_readback_completes_in_hindi_and_marathi(language):
    """The child reads the model answer back; STT supplies Devanagari.

    Deepgram runs Hindi/Marathi on Nova-3 with the base ``hi``/``mr`` language
    tag, so the read-along text is Devanagari exactly like the seeded chunks.
    """
    tutor, question, progress, closed = _readback_harness(language)
    expected = question.expected_answer
    words = expected.split()
    split = len(words) // 2

    assert asyncio.run(tutor._start_readback(question, progress)) is True
    assert tutor.spoken == [(expected, False)]

    # Deepgram commits a segment at each pause, so the read-along arrives in
    # pieces; every piece must be kept.
    asyncio.run(
        tutor.handle_student_text(" ".join(words[:split]), source="deepgram")
    )
    asyncio.run(
        tutor.handle_student_text(" ".join(words[split:]), source="deepgram")
    )
    heard = [message for message in tutor.sent if message["type"] == "readback.result"]
    assert heard[-1]["text"] == expected

    asyncio.run(tutor.handle_readback_done(""))

    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    assert closed == [True]
    assert progress.complete is True
    assert progress.missing_labels == []
    assert progress.landed_labels == labels
    assert tutor.sent[-2]["type"] == "transcript.final"
    assert tutor.sent[-2]["source"] == "readback"
    assert tutor.sent[-2]["text"] == expected


@pytest.mark.parametrize(
    "language,partial,landed_count",
    [
        # Hindi has two points; "हामिद" covers only the first.
        ("hi", "हामिद", 1),
        # Marathi's first question has one point; "गोष्टी" is not it.
        ("mr", "गोष्टी", 0),
    ],
)
def test_partial_readback_advances_without_credit(language, partial, landed_count):
    """Saying only part of the answer does not fake the missing points."""
    tutor, question, progress, closed = _readback_harness(language)

    assert asyncio.run(tutor._start_readback(question, progress)) is True
    asyncio.run(tutor.handle_student_text(partial, source="deepgram"))
    asyncio.run(tutor.handle_readback_done(""))

    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    assert closed == [False]
    assert progress.complete is False
    assert progress.landed_labels == labels[:landed_count]
    assert progress.missing_labels == labels[landed_count:]


def test_speak_stops_the_rest_of_a_line_after_a_barge_in():
    tutor = _tutor()
    tutor._speech_epoch = 0
    tutor._said_lines = set()
    tutor._last_coach_line = ""
    pushed: list[object] = []

    async def push(frame, direction):
        pushed.append(frame)

    async def run_db(work):
        return work()

    tutor.push_frame = push  # type: ignore[method-assign]
    tutor._run_db = run_db  # type: ignore[method-assign]
    tutor._record_assistant_turn = lambda text: None  # type: ignore[method-assign]

    async def run() -> None:
        task = asyncio.create_task(
            TutorProcessor.speak(tutor, "A. B?", parts=["A.", "B?"], pause_s=0.2)
        )
        await asyncio.sleep(0.05)
        tutor._speech_epoch += 1
        await task

    asyncio.run(run())

    assert len(pushed) == 1
