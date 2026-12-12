"""The one pause decision: nudge a mid-answer pause, grade a finished turn."""

from __future__ import annotations

import array
import asyncio
from types import SimpleNamespace

from app.providers.deepgram.word_alignment import ALIGNMENT_VERSION, ENVELOPE_VERSION
from app.tutor.engine.tutor_processor import TutorProcessor
from app.tutor.pedagogy.continuation import (
    advances_answer,
    continuation_span,
    expected_continuation,
)
from app.tutor.text_utils import normalize
from app.voice.speech_assets import SAMPLE_RATE, TTSClip
from app.voice.word_marks import WordMarks

ANSWER = (
    "Photosynthesis is the process in which green plants use sunlight, "
    "carbon dioxide and water to make food."
)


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
    tutor.sent = []

    async def send(payload: dict) -> None:
        tutor.sent.append(payload)

    tutor.send = send  # type: ignore[method-assign]
    tutor.lock = asyncio.Lock()
    progress = SimpleNamespace(landed_labels=[], attempts=0)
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


def _patch_settings(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.tutor.engine.tutor_processor.get_settings", lambda: _Settings()
    )


def test_a_mid_answer_pause_is_nudged_not_graded(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.spoken == [
        expected_continuation(_question(), "Photosynthesis is the process")
    ]
    assert tutor.graded == []


def test_a_filler_inside_the_answer_still_gets_the_continuation(monkeypatch):
    """A spoken "uh" is not a new word; it must not break the pause nudge."""
    _patch_settings(monkeypatch)
    heard = "Photosynthesis is the process, uh, in which"
    tutor = _tutor(_question(), text=heard)

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    line = expected_continuation(_question(), heard)
    assert line
    assert handled is True
    assert tutor.spoken == [line]
    assert line != _question().expected_answer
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


def test_a_later_fragment_is_not_continued(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="green plants use sunlight")

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    # Restarting at the answer's opening is not a continuation. The caller
    # grades the turn, and the ladder names the next point.
    assert handled is False
    assert tutor.spoken == []
    assert tutor.graded == []


def test_the_same_gap_is_nudged_once_then_graded(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    first = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))
    second = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert first is True
    # The same clause is never repeated verbatim; the next deadline grades.
    assert second is False
    expected = expected_continuation(_question(), "Photosynthesis is the process")
    assert tutor.spoken == [expected]


def test_sarvam_and_deepgram_share_the_decision(monkeypatch):
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    tutor.stt_provider = "deepgram"
    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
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

    span = continuation_span(_question(), "Photosynthesis is the process")
    assert span is not None
    assert handled is True
    assert tutor.spoken == []
    assert len(played) == 1
    clip, text = played[0]
    assert text == span.text
    # The slice bypasses the TTS sink, so the tutor text must be sent here or
    # the child hears the line with nothing on screen.
    assert tutor.sent == [{"type": "assistant", "text": text, "streaming": True}]
    # A delayed final may grade the same continuation; the duplicate guard
    # must know the slice already spoke it.
    assert normalize(text) in tutor._said_lines
    # The slice covers the computed span exactly, not a hard-coded pair.
    marks = answer_clip.words.words
    expected_ms = marks[span.end - 1].end_ms - marks[span.start].start_ms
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

    span = continuation_span(_question(), "Photosynthesis is the process")
    assert span is not None
    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert played == []
    assert tutor.spoken == [span.text]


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
