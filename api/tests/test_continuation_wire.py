"""L3 sentence-strip wire data on the continuation (coach) frame.

Expected tokens and indices are written out in full. They are never computed
by calling the code under test. The field is additive: frames without a
spoken continuation carry no ``continuation`` key, and no coverage number is
invented (DECISIONS D9's formula has no backend source yet).
"""

from __future__ import annotations

import array
import asyncio
from types import SimpleNamespace

from app.providers.deepgram.word_alignment import ALIGNMENT_VERSION
from app.tutor.engine.graded_line import speak_graded_line
from app.tutor.engine.tutor_processor import TutorProcessor, _assistant_payload
from app.tutor.pedagogy.continuation import ContinuationSpan, continuation_wire
from app.tutor.text_utils import normalize
from app.voice.speech_assets import SAMPLE_RATE, TTSClip
from app.voice.word_marks import WordMarks

ANSWER = (
    "Photosynthesis is the process in which green plants use sunlight, "
    "carbon dioxide and water to make their own food, which is glucose, "
    "and release oxygen."
)
# Token indices in ANSWER:
#   0 Photosynthesis  1 is        2 the         3 process    4 in
#   5 which           6 green     7 plants      8 use        9 sunlight,
#  10 carbon         11 dioxide  12 and       13 water     14 to
#  15 make           16 their     17 own       18 food,     19 which
#  20 is             21 glucose,  22 and       23 release   24 oxygen.
TOKENS = [
    "Photosynthesis", "is", "the", "process", "in", "which", "green", "plants",
    "use", "sunlight,", "carbon", "dioxide", "and", "water", "to", "make",
    "their", "own", "food,", "which", "is", "glucose,", "and", "release",
    "oxygen.",
]
LIT_AFTER_PROCESS = "the process in which green plants"
# heard="Photosynthesis is the process" -> frontier token 3 (heard_up_to=4),
# spoken span [2, 8): overlap "the process" plus new "in which green plants".
WIRE_AFTER_PROCESS = {
    "tokens": TOKENS,
    "heard_up_to": 4,
    "span_start": 2,
    "span_end": 8,
}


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


def test_continuation_wire_shape_after_process() -> None:
    wire = continuation_wire(_question(), "Photosynthesis is the process")

    assert wire == WIRE_AFTER_PROCESS


def test_continuation_wire_accepts_the_span_the_caller_already_chose() -> None:
    span = ContinuationSpan(start=2, end=8, text=LIT_AFTER_PROCESS)

    wire = continuation_wire(
        _question(), "Photosynthesis is the process", span=span
    )

    assert wire == WIRE_AFTER_PROCESS


def test_continuation_wire_at_a_sentence_boundary() -> None:
    question = _question(
        "Stomata are tiny pores on leaves. They allow gas exchange: "
        "carbon dioxide goes in, oxygen goes out, and water vapour is released."
    )

    wire = continuation_wire(question, "Stomata are tiny pores on leaves.")

    assert wire == {
        "tokens": [
            "Stomata", "are", "tiny", "pores", "on", "leaves.", "They", "allow",
            "gas", "exchange:", "carbon", "dioxide", "goes", "in,", "oxygen",
            "goes", "out,", "and", "water", "vapour", "is", "released.",
        ],
        # The frontier token ends the sentence, so the heard prefix and the
        # next span meet exactly: no overlap echo across the boundary.
        "heard_up_to": 6,
        "span_start": 6,
        "span_end": 9,
    }


def test_continuation_wire_is_none_when_there_is_no_continuation() -> None:
    question = _question()

    assert continuation_wire(question, "I like pizza and football") is None
    assert continuation_wire(question, "Photosynthesis") is None
    assert continuation_wire(question, "") is None


def test_assistant_payload_omits_continuation_by_default() -> None:
    assert _assistant_payload(
        "x", reveal=False, reveal_id=None, streaming=True
    ) == {"type": "assistant", "text": "x", "streaming": True}
    assert _assistant_payload(
        "x", reveal=False, reveal_id=None, streaming=True,
        continuation=WIRE_AFTER_PROCESS,
    ) == {
        "type": "assistant",
        "text": "x",
        "streaming": True,
        "continuation": WIRE_AFTER_PROCESS,
    }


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


def _tutor(question: SimpleNamespace, *, text: str = "") -> TutorProcessor:
    tutor = object.__new__(TutorProcessor)
    tutor.finished = False
    tutor.session = SimpleNamespace(id="ses-test", status="active", language="en")
    tutor.stt_provider = "sarvam"
    tutor.voice_provider = "browser"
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
    tutor.idle_coach_s = 0.0
    tutor._echo_reference = ""
    tutor._last_assistant_text = ""
    tutor._speech_epoch = 0
    tutor.on_speaking_changed = None
    # Real speak() runs (browser text path); only its playback-clock hooks
    # are stubbed so no playback task is scheduled in the test.
    tutor.on_assistant_started = lambda: None
    tutor.on_assistant_finished = lambda *args, **kwargs: None

    async def send(payload: dict) -> None:
        tutor.sent.append(payload)

    tutor.send = send  # type: ignore[method-assign]
    tutor.lock = asyncio.Lock()
    progress = SimpleNamespace(
        stage="collect", landed_labels=[], attempts=0, chunk_states={}
    )
    tutor._current = lambda: (question, progress)
    tutor.spoken: list[tuple[str, dict]] = []

    async def run_db(work):
        return work()

    tutor._run_db = run_db
    tutor._record_pause_nudge = lambda *args, **kwargs: None
    return tutor


def test_pause_continuation_frame_carries_the_strip_data(monkeypatch) -> None:
    """Mid-answer pause: the spoken continuation frame carries the strip."""
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert tutor.sent == [
        {
            "type": "assistant",
            "text": LIT_AFTER_PROCESS,
            "audio": None,
            "mime": None,
            "continuation": WIRE_AFTER_PROCESS,
        }
    ]


def _clip(answer: str) -> TTSClip:
    tokens = answer.split()
    marks = WordMarks.build(
        tokens,
        [index * 200 for index in range(len(tokens))],
        text=answer,
        duration_ms=len(tokens) * 200,
        source=ALIGNMENT_VERSION,
    )
    return TTSClip(
        cache_key="answer",
        text=answer,
        language="en",
        sample_rate=SAMPLE_RATE,
        duration_ms=len(tokens) * 200,
        words=marks,
        pcm=array.array("h", [0] * int(SAMPLE_RATE * len(tokens) * 0.2)),
        marks_source=ALIGNMENT_VERSION,
    )


def test_clipped_continuation_frame_carries_the_strip_data(monkeypatch) -> None:
    """Stored-clip slice playback sends its own assistant frame; same field."""
    _patch_settings(monkeypatch)
    tutor = _tutor(_question(), text="Photosynthesis is the process")
    played: list[str] = []
    answer_clip = _clip(ANSWER)

    async def clip_for(text: str) -> TTSClip:
        assert text == ANSWER
        return answer_clip

    async def play_clip(clip: TTSClip, *, text: str = "") -> bool:
        played.append(text)
        return True

    tutor.clip_for = clip_for
    tutor.play_clip = play_clip

    handled = asyncio.run(tutor._run_pause_nudge_body(tutor._pending_stt))

    assert handled is True
    assert played == [LIT_AFTER_PROCESS]
    assert tutor.sent == [
        {
            "type": "assistant",
            "text": LIT_AFTER_PROCESS,
            "streaming": True,
            "continuation": WIRE_AFTER_PROCESS,
        }
    ]


def test_graded_continuation_frame_carries_the_strip_data(monkeypatch) -> None:
    """Graded stall: the continuation spoken for the turn carries the strip."""
    _patch_settings(monkeypatch)
    question = _question()
    heard = "Photosynthesis is the process"
    tutor = _tutor(question, text=heard)

    async def speak(line: str, **kwargs) -> bool:
        tutor.spoken.append((line, kwargs))
        tutor._said_lines.add(normalize(line))
        return True

    tutor.speak = speak  # type: ignore[method-assign]
    result = SimpleNamespace(
        stage="collect",
        assistant_text="water",
        complete=False,
        advance=False,
        completion=None,
        meta={"coach_reason": "stalled"},
    )

    played = asyncio.run(
        speak_graded_line(tutor, question, result, heard, repeat_attempt=False)
    )

    assert played is True
    assert [line for line, _kwargs in tutor.spoken] == [LIT_AFTER_PROCESS]
    assert tutor.spoken[-1][1]["continuation"] == WIRE_AFTER_PROCESS
