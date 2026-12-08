"""The one pause decision: nudge a mid-answer pause, grade a finished turn."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.services.pipecat_tutor import TutorProcessor

ANSWER = "Photosynthesis is the process in which green plants make food."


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
            {"label": "green plants make food", "spoken": "green plants make food"},
        ],
        prompt="What is photosynthesis?",
    )


def _tutor(question: SimpleNamespace, *, text: str = "") -> TutorProcessor:
    tutor = object.__new__(TutorProcessor)
    tutor.finished = False
    tutor.session = SimpleNamespace(status="active", language="en")
    tutor.stt_provider = "sarvam"
    tutor._assistant_speaking = False
    tutor._vad_speaking = False
    tutor._pending_stt = text
    tutor._last_interim = ""
    tutor._last_interim_at = 0.0
    tutor._coach_question_id = question.id
    tutor._last_coach_at = 0.0
    tutor._last_coach_line = ""
    tutor._pause_nudge_at = 0.0
    tutor._nudge_key = None
    tutor._nudge_at = 0.0
    tutor._said_lines = set()
    tutor.lock = asyncio.Lock()
    progress = SimpleNamespace(landed_labels=[], attempts=0)
    tutor._current = lambda: (question, progress)
    tutor.graded: list[tuple[str, str]] = []
    tutor.spoken: list[str] = []

    async def run_db(work):
        return work()

    tutor._run_db = run_db
    tutor._record_pause_nudge = lambda *args, **kwargs: None

    async def speak(line: str, **kwargs) -> None:
        tutor.spoken.append(line)

    async def grade(line: str, source: str = "sarvam") -> None:
        tutor.graded.append((line, source))

    tutor.speak = speak
    tutor.handle_student_text = grade
    return tutor


class _Settings:
    pause_nudge_min_words = 3
    pause_nudge_cooldown_s = 0.0
    semantic_grader_timeout_s = 0.9


def _patch_settings(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.pipecat_tutor.get_settings", lambda: _Settings()
    )


def test_a_mid_answer_pause_is_nudged_not_graded(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.spoken == ["Process in which green plants."]
    assert tutor.graded == []


def test_a_complete_answer_is_graded_not_nudged(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text=ANSWER)

    asyncio.run(tutor._decide_pending(ANSWER))

    assert tutor.spoken == []
    assert tutor.graded == [(ANSWER, "sarvam")]


def test_a_later_fragment_returns_to_the_answer_opening(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="green plants make food")

    asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert tutor.spoken == ["Photosynthesis is the process in which."]
    assert tutor.graded == []


def test_the_same_gap_is_nudged_once_then_graded(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    first = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))
    second = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert first is True
    assert second is False
    assert tutor.spoken == ["Process in which green plants."]


def test_sarvam_and_deepgram_share_the_decision(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    tutor.stt_provider = "deepgram"
    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.graded == []
