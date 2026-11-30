from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.services.pipecat_tutor import TutorProcessor


def _tutor() -> TutorProcessor:
    tutor = object.__new__(TutorProcessor)
    tutor._readback_mode = False
    tutor._readback_text = ""
    tutor._awaiting_echo = False
    tutor._echo_reference = "old line"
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
