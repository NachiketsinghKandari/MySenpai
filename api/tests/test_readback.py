from __future__ import annotations

import asyncio
import threading
import time
from types import SimpleNamespace

import pytest

from app.database_models import QuestionProgress
from app.seed import HINDI_QUESTIONS, MARATHI_QUESTIONS, QUESTIONS
from app.tutor.pedagogy.coaching import needs_practice_message
from app.tutor.pedagogy.grading import evaluate_answer
from app.tutor.engine.tutor_processor import TutorProcessor
from app.voice.word_marks import WordMarks


def _tutor() -> TutorProcessor:
    tutor = object.__new__(TutorProcessor)
    tutor._readback_mode = False
    tutor._readback_text = ""
    tutor._readback_target = ""
    tutor._awaiting_echo = False
    tutor._echo_reference = "old line"
    tutor._assistant_speaking = False
    tutor._assistant_stopped_at = 0.0
    tutor.finished = False
    tutor.session = SimpleNamespace(status="active", language="en")
    tutor.sent = []
    tutor.spoken = []
    tutor.revealed = []
    tutor.db = SimpleNamespace(commit=lambda: None)
    tutor._db_lock = threading.Lock()
    tutor._advance_after_reveal = None
    tutor._follow_up_after_reveal = ""
    tutor._reveal_task = None
    tutor._readback_cap_task = None
    tutor._readback_cap_s = 20.0
    tutor.on_question_start = None
    tutor.prefetch = None
    tutor._prefetch_task = None
    tutor._asked_first = False

    async def send(payload: dict) -> None:
        tutor.sent.append(payload)

    async def speak(
        text: str,
        *,
        parts=None,
        echo_reference: bool = True,
        pause_s: float = 0.0,
        repeatable: bool = False,
        reveal: bool = False,
        record: bool = True,
    ) -> None:
        tutor.spoken.append((text, echo_reference))
        if reveal:
            tutor.revealed.append(text)

    tutor.send = send  # type: ignore[method-assign]
    tutor.speak = speak  # type: ignore[method-assign]
    return tutor


def _question(answer: str = "Plants make food."):
    return SimpleNamespace(
        id="q1",
        expected_answer=answer,
        recall_chunks=[{"label": "plants make food", "spoken": "plants make food"}],
    )


@pytest.mark.asyncio
async def test_the_answer_clip_is_warmed_when_the_question_is_asked():
    tutor = _tutor()
    seen: list[str] = []

    async def prefetch(text: str) -> None:
        seen.append(text)

    tutor.prefetch = prefetch
    tutor._prefetch_answer(_question())
    await asyncio.sleep(0)

    assert seen == ["Plants make food."]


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


def test_readback_reveal_lists_answer_words_not_grading_labels():
    tutor = _tutor()
    question = _question("Plants make food and release oxygen.")
    question.recall_chunks = [
        {"label": "plants make food", "spoken": "plants make food"},
        {"label": "releases oxygen", "spoken": "release oxygen"},
    ]

    started = asyncio.run(tutor._start_readback(question, SimpleNamespace()))

    assert started is True
    reveal = tutor.sent[0]
    assert reveal["points"] == ["plants make food", "release oxygen"]


def test_readback_without_a_written_answer_uses_the_key_points():
    tutor = _tutor()
    started = asyncio.run(tutor._start_readback(_question(""), SimpleNamespace()))

    assert started is True
    assert tutor._readback_mode is True
    assert tutor.spoken == [("plants make food", False)]
    assert tutor.sent[0]["answer"] == "plants make food"


def test_readback_with_no_target_at_all_falls_back():
    tutor = _tutor()
    question = SimpleNamespace(id="q1", expected_answer="", recall_chunks=[])
    started = asyncio.run(tutor._start_readback(question, SimpleNamespace()))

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
    """A production question for the requested lesson language."""
    if language == "en":
        source = QUESTIONS
    elif language == "hi":
        source = HINDI_QUESTIONS
    else:
        source = MARATHI_QUESTIONS
    data = source[0]
    return SimpleNamespace(
        id=data["id"],
        prompt=data.get("prompt", ""),
        prompt_hi=data.get("prompt_hi"),
        prompt_hinglish=data.get("prompt_hinglish"),
        prompt_mr=data.get("prompt_mr"),
        hint=data.get("hint", ""),
        hint_hi=data.get("hint_hi"),
        hint_hinglish=data.get("hint_hinglish"),
        hint_mr=data.get("hint_mr"),
        expected_answer=data["expected_answer"],
        recall_chunks=data["recall_chunks"],
        traps=data.get("traps", []),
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


def _handler_harness(language: str):
    """A tutor wired for handle_student_text(), with the DB/grader stubbed.

    This is the missing link between evaluate_answer() returning
    awaiting_echo and the live handler actually opening the readback.
    """
    tutor = _tutor()
    question = _seeded_question(language)
    progress = QuestionProgress(
        id="prg-test",
        session_id="ses-test",
        question_id=question.id,
        stage="collect",
        attempts=0,
        landed_labels=[],
        missing_labels=[str(chunk["label"]) for chunk in question.recall_chunks],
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
    tutor._coach_task = None
    tutor._idle_timer = None
    tutor._grade_epoch = 0
    tutor._pending_stt = ""
    tutor._last_interim = ""
    tutor._coach_steps = {question.id: 0}
    tutor._said_lines = set()
    tutor._last_coach_line = ""
    tutor._pause_nudge_at = 0.0
    tutor._last_student_text = ""
    tutor._awaiting_echo = False

    async def run_db(work):
        return work()

    def apply(question_, progress_, text, source, semantic_landed=None):
        previous_landed = set(progress_.landed_labels or [])
        result = evaluate_answer(
            question_,
            text,
            landed=list(progress_.landed_labels or []),
            stage=progress_.stage,
            attempts=progress_.attempts,
            coach_step=tutor.coach_step(question_.id),
            previous_text=tutor._last_student_text,
            awaiting_echo=tutor._awaiting_echo,
            language=language,
            chunk_states=dict(progress_.chunk_states or {}),
            correction_tries=dict(progress_.correction_tries or {}),
        )
        tutor._last_student_text = text
        progress_.stage = result.stage
        progress_.attempts = int(result.meta.get("attempts", progress_.attempts + 1))
        progress_.landed_labels = result.landed
        progress_.missing_labels = result.missing
        progress_.chunk_states = dict(
            result.meta.get("chunk_states") or result.chunk_states or {}
        )
        progress_.correction_tries = dict(result.meta.get("correction_tries") or {})
        tutor._awaiting_echo = bool(result.meta.get("awaiting_echo"))
        # Mirror session_writer: a landed point resets the ladder, and a coach
        # decision stores the rung it reached. Without this the harness graded
        # every turn at rung 0, so the terminal rung was unreachable.
        for label in result.landed:
            if label not in previous_landed:
                tutor._coach_steps[question_.id] = 0
        if result.meta.get("coach_reason"):
            tutor._coach_steps[question_.id] = int(
                result.meta.get("coach_step", tutor.coach_step(question_.id))
            )
        return result, {
            "stage": progress_.stage,
            "landed_labels": progress_.landed_labels,
            "missing_labels": progress_.missing_labels,
            "complete": False,
        }

    tutor._run_db = run_db  # type: ignore[method-assign]
    tutor._apply_student_turn = apply  # type: ignore[method-assign]
    tutor._flush_pending = lambda commit=True: None  # type: ignore[method-assign]
    return tutor, question, progress


def test_the_first_question_waits_for_the_client_ready_frame():
    tutor, question, _progress = _handler_harness("en")

    asyncio.run(tutor.on_client_ready())
    asyncio.run(tutor.on_client_ready())

    # The prompt is spoken once, after the browser says it can play audio.
    assert tutor.spoken == [(question.prompt, True)]
    assert tutor._asked_first is True


def test_a_clean_complete_answer_moves_on_without_replaying_the_answer():
    tutor, question, progress = _handler_harness("en")
    question.follow_up = None
    advances: list[tuple[str, bool]] = []

    async def fake_advance(intro: str, *, advanced: bool = False) -> None:
        advances.append((intro, advanced))

    tutor._advance = fake_advance  # type: ignore[method-assign]

    asyncio.run(tutor.handle_student_text(question.expected_answer))

    # The child already said every point. A full-answer reveal or a fixed
    # praise line here only repeated the same content and delayed the next
    # question.
    assert not any(payload["type"] == "answer.reveal" for payload in tutor.sent)
    assert tutor.revealed == []
    assert tutor.spoken == []
    assert progress.complete is True
    assert tutor.index == 1
    assert advances == [("", True)]


def test_the_reveal_carries_the_canonical_marks_when_the_clip_exists():
    tutor, question, progress = _handler_harness("en")
    question.follow_up = None
    # One corrected point keeps the answer out of the clean path without
    # leaving the question incomplete, so the reveal has a clip to mark up.
    progress.correction_tries = {
        str(chunk["label"]): 1 for chunk in question.recall_chunks[:1]
    }
    tokens = question.expected_answer.split()
    duration = len(tokens) * 300 + 200
    marks = WordMarks.build(
        tokens,
        [index * 300 for index in range(len(tokens))],
        text=question.expected_answer,
        duration_ms=duration,
        source="stt-nova3-v1",
        ends_ms=[
            index * 300 + 280 for index in range(len(tokens))
        ],
    )

    async def clip_for(_text: str):
        return SimpleNamespace(words=marks)

    tutor.clip_for = clip_for

    asyncio.run(tutor.handle_student_text(question.expected_answer))

    reveal = next(payload for payload in tutor.sent if payload["type"] == "answer.reveal")
    assert reveal["marks"] == marks.as_dict()
    assert reveal["duration_ms"] == duration
    assert reveal["text_sha256"] == marks.text_sha256
    assert reveal["marks_source"] == "stt-nova3-v1"
    assert progress.complete is True


def test_a_corrected_complete_answer_gives_the_answer_without_a_repeat():
    tutor, question, progress = _handler_harness("en")
    question.follow_up = None
    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    # Five of six points needed a correction on the way to the answer. The
    # child left nothing out at the close, so the answer is spoken once and
    # the lesson moves on.
    progress.correction_tries = {label: 1 for label in labels[:-1]}

    asyncio.run(tutor.handle_student_text(question.expected_answer))

    reveal = next(payload for payload in tutor.sent if payload["type"] == "answer.reveal")
    assert reveal["mode"] == "show"
    assert reveal["answer"] == question.expected_answer
    assert tutor.revealed == [question.expected_answer]
    assert tutor._readback_mode is False
    assert tutor._readback_target == ""
    assert tutor._advance_after_reveal == "next"
    assert progress.complete is True
    assert tutor.index == 1


def test_explicit_help_with_a_small_gap_does_not_start_a_readback():
    """Missing one point of six gets the answer, not a whole-answer repeat."""
    tutor, question, progress = _handler_harness("en")
    question.follow_up = None
    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    progress.landed_labels = labels[:-1]
    progress.chunk_states = {label: "correct" for label in labels[:-1]}

    asyncio.run(tutor.handle_student_text("I don't know", source="typed"))

    reveal = next(payload for payload in tutor.sent if payload["type"] == "answer.reveal")
    assert reveal["mode"] == "show"
    assert reveal["answer"] == question.expected_answer
    assert tutor._readback_mode is False
    assert tutor._advance_after_reveal == "next"
    assert tutor.index == 1


_STALLS = (
    "I am still thinking about it",
    "It is on the tip of my tongue",
    "I need a moment to think",
    "Let me think about that",
    "Something like that",
    "I am not certain",
    "I have forgotten",
    "That is all I can say",
)


def _drive_to_reveal(tutor, *, limit: int = 8):
    """Grade distinct stalls until the terminal rung reveals the answer.

    Returns ``(reveal_payload, lines_spoken_before_the_reveal)``. Distinct
    utterances are used because the handler correctly ignores an exact repeat
    of the turn it just graded. The full answer must not have been spoken as an
    ordinary coaching line on any earlier turn.
    """
    for text in _STALLS[:limit]:
        before_sent = len(tutor.sent)
        before_spoken = len(tutor.spoken)
        asyncio.run(tutor.handle_student_text(text))
        for payload in tutor.sent[before_sent:]:
            if payload["type"] == "answer.reveal":
                return payload, tutor.spoken[:before_spoken]
    raise AssertionError("no answer.reveal within the ladder")


def test_a_near_complete_stalled_answer_reveals_and_advances():
    """The last missing point's rung must reveal the answer and close."""
    tutor, question, progress = _handler_harness("en")
    question.follow_up = None
    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    progress.landed_labels = labels[:-1]
    progress.chunk_states = {label: "correct" for label in labels[:-1]}
    progress.attempts = 4

    reveal, spoken_before = _drive_to_reveal(tutor)

    assert reveal["answer"] == question.expected_answer
    assert reveal["mode"] == "show"
    assert question.expected_answer not in [line for line, _ in spoken_before]
    assert tutor._advance_after_reveal == "next"
    assert tutor.index == 1


def test_two_missing_points_reveal_before_the_answer_is_spoken():
    """The observed live case: 4/6 landed, the model answer is a completion."""
    tutor, question, progress = _handler_harness("en")
    question.follow_up = None
    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    progress.landed_labels = labels[:4]
    progress.chunk_states = {label: "correct" for label in labels[:4]}
    progress.attempts = 1

    reveal, spoken_before = _drive_to_reveal(tutor)

    assert reveal["answer"] == question.expected_answer
    assert reveal["mode"] == "show"
    assert spoken_before, "the child was never given a point before the reveal"
    assert question.expected_answer not in [line for line, _ in spoken_before]
    assert tutor.revealed == [question.expected_answer]
    assert tutor._readback_mode is False
    assert tutor._readback_target == ""
    assert tutor._advance_after_reveal == "next"
    assert tutor.index == 1


def test_a_failed_answer_opens_the_readback_after_the_reveal():
    """A mostly missing answer models the answer and waits for the repeat."""
    tutor, question, _progress = _handler_harness("en")
    question.follow_up = None

    reveal, spoken_before = _drive_to_reveal(tutor)

    assert reveal["answer"] == question.expected_answer
    assert reveal["mode"] == "say"
    assert question.expected_answer not in [line for line, _ in spoken_before]
    assert tutor.revealed == [question.expected_answer]
    assert tutor._readback_mode is True
    assert tutor._readback_target == question.expected_answer
    assert tutor.index == 0


def test_a_too_short_fragment_names_a_point_not_the_whole_answer():
    tutor, question, _progress = _handler_harness("en")
    question.follow_up = None

    asyncio.run(tutor.handle_student_text("blue sky", source="typed"))

    assert not [payload for payload in tutor.sent if payload["type"] == "answer.reveal"]
    assert tutor.spoken
    line = tutor.spoken[0][0]
    assert line != question.expected_answer
    assert line in question.expected_answer
    assert tutor.revealed == []
    assert tutor._readback_mode is False


def test_a_duplicate_main_answer_does_not_close_the_follow_up():
    tutor, question, progress = _handler_harness("en")
    progress.stage = "followup"
    tutor._last_student_text = question.expected_answer
    before = len(tutor.sent)

    asyncio.run(tutor.handle_student_text(question.expected_answer))

    new_events = tutor.sent[before:]
    assert not any(payload["type"] == "answer.reveal" for payload in new_events)
    assert not any(payload["type"] == "transcript.final" for payload in new_events)
    assert progress.stage == "followup"


def test_the_readback_cap_closes_for_practice_and_advances():
    tutor, question, progress = _handler_harness("en")
    tutor._readback_mode = True
    tutor._readback_target = question.expected_answer
    advances: list[tuple[str, bool]] = []

    async def fake_advance(intro: str, *, advanced: bool = False) -> None:
        advances.append((intro, advanced))

    tutor._advance = fake_advance  # type: ignore[method-assign]

    asyncio.run(tutor._readback_cap_after(0.01))

    assert tutor._readback_mode is False
    assert tutor._readback_target == ""
    assert tutor.spoken[-1][0] == needs_practice_message("en")
    assert progress.complete is False
    assert tutor.index == 1
    assert advances == [("", True)]


@pytest.mark.parametrize("language", ["hi", "mr"])
def test_explicit_help_models_the_full_answer_and_reads_it_back(language):
    """Help models the whole answer, then waits for the child to repeat it."""
    tutor, question, _progress = _handler_harness(language)
    help_text = "मुझे नहीं पता" if language == "hi" else "मला माहीत नाही"

    asyncio.run(tutor.handle_student_text(help_text, source="typed"))

    assert tutor._readback_mode is True
    assert tutor._awaiting_echo is True
    reveal = [m for m in tutor.sent if m["type"] == "answer.reveal"]
    assert reveal and reveal[0]["answer"] == question.expected_answer
    assert tutor.spoken and tutor.spoken[0][0] == question.expected_answer
    assert not any("?" in text for text, _ in tutor.spoken)


def test_next_question_during_readback_skips_instead_of_grading():
    """A child asking for the next question must not be stuck in the read-along."""
    tutor, _question, _progress = _handler_harness("en")
    tutor._readback_mode = True
    called: list[str] = []

    async def skip(text: str) -> None:
        called.append(text)

    tutor._skip_readback = skip  # type: ignore[method-assign]

    asyncio.run(tutor.handle_student_text("next question", source="typed"))

    assert called == ["next question"]


def test_partial_readback_keeps_missing_points_after_the_real_close():
    """The real close must not erase what the child missed."""
    tutor, question, progress, _ = _readback_harness("hi")
    tutor.db = SimpleNamespace(commit=lambda: None)
    tutor._pending_turns = []
    tutor._pending_obs = []
    tutor._coach_steps = {question.id: 0}
    tutor.session.current_question_index = 0
    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    progress.landed_labels = labels[:1]
    progress.missing_labels = labels[1:]
    progress.complete = False

    TutorProcessor._close_and_advance(tutor, question, progress, complete=False)

    assert progress.complete is False
    assert progress.missing_labels == labels[1:]
    assert tutor.index == 1
    assert tutor._awaiting_echo is False


def test_complete_readback_clears_the_missing_points():
    tutor, question, progress, _ = _readback_harness("hi")
    tutor.db = SimpleNamespace(commit=lambda: None)
    tutor._pending_turns = []
    tutor._pending_obs = []
    tutor._coach_steps = {question.id: 0}
    tutor.session.current_question_index = 0
    progress.complete = True
    progress.missing_labels = ["stale"]

    TutorProcessor._close_and_advance(tutor, question, progress, complete=True)

    assert progress.missing_labels == []


def test_readback_fallback_target_credits_a_verbatim_read():
    """Spoken and label may differ; reading the model target still counts."""
    tutor = _tutor()
    question = SimpleNamespace(
        id="q-fallback",
        expected_answer="",
        follow_up=None,
        recall_chunks=[
            {
                "label": "plants make their own food",
                "accepts": [],
                "spoken": "leaves cook sugar",
            }
        ],
    )
    progress = QuestionProgress(
        id="prg-fallback",
        session_id="ses-test",
        question_id=question.id,
        stage="collect",
        attempts=1,
        landed_labels=[],
        missing_labels=["plants make their own food"],
        complete=False,
    )
    tutor.session = SimpleNamespace(
        id="ses-test", status="active", language="en"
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
    tutor._close_and_advance = (  # type: ignore[method-assign]
        lambda q, p, *, complete: closed.append(complete)
    )

    async def advance(*args, **kwargs):
        return None

    tutor._advance = advance  # type: ignore[method-assign]
    target = "leaves cook sugar"

    assert asyncio.run(tutor._start_readback(question, progress)) is True
    assert tutor._readback_target == target
    asyncio.run(tutor.handle_readback_done(target))

    assert progress.landed_labels == ["plants make their own food"]
    assert closed == [True]


def test_silence_with_no_attempts_does_not_arm_the_echo_flag():
    """An unattended child must not return to a forced echo advance."""
    tutor = _tutor()
    question = SimpleNamespace(
        id="q-silence",
        expected_answer="Plants make food.",
        hint="",
        hint_hi=None,
        hint_hinglish=None,
        hint_mr=None,
        recall_chunks=[{"label": "plants make food", "spoken": "plants make food"}],
        follow_up=None,
    )
    progress = SimpleNamespace(
        stage="collect",
        attempts=0,
        landed_labels=[],
        missing_labels=["plants make food"],
        complete=False,
    )
    tutor.session = SimpleNamespace(id="ses-test", status="active", language="en")
    tutor.index = 0
    tutor.questions = [question]
    tutor.progress = {question.id: progress}
    tutor.lock = asyncio.Lock()
    tutor._coach_steps = {question.id: 2}
    tutor._nudge_key = None
    tutor._nudge_at = 0.0
    tutor._said_lines = set()
    tutor._last_coach_line = ""
    tutor._pending_obs = []
    tutor._pending_turns = []
    tutor._readback_mode = False
    readback_called = []

    async def run_db(work):
        return work()

    tutor._run_db = run_db  # type: ignore[method-assign]

    async def speak(text, *, parts=None, echo_reference=True, pause_s=0.0):
        tutor.spoken.append((text, echo_reference))

    tutor.speak = speak  # type: ignore[method-assign]

    async def start_readback(q, p):
        readback_called.append(True)
        return True

    tutor._start_readback = start_readback  # type: ignore[method-assign]

    asyncio.run(tutor._coach_on_silence_body())

    assert readback_called == []
    assert tutor._awaiting_echo is False


def test_silence_models_the_full_answer_at_the_last_rung():
    """The last rung models the whole answer and closes the question."""
    tutor = _tutor()
    question = SimpleNamespace(
        id="q-silence",
        expected_answer="Plants make food.",
        hint="",
        hint_hi=None,
        hint_hinglish=None,
        hint_mr=None,
        recall_chunks=[{"label": "plants make food", "spoken": "plants make food"}],
        follow_up=None,
    )
    progress = SimpleNamespace(
        stage="collect",
        attempts=1,
        landed_labels=[],
        missing_labels=["plants make food"],
        complete=False,
    )
    tutor.session = SimpleNamespace(id="ses-test", status="active", language="en")
    tutor.index = 0
    tutor.questions = [question]
    tutor.progress = {question.id: progress}
    tutor.lock = asyncio.Lock()
    tutor._coach_steps = {question.id: 2}
    tutor._nudge_key = None
    tutor._nudge_at = 0.0
    tutor._said_lines = set()
    tutor._last_coach_line = ""
    tutor._pending_obs = []
    tutor._pending_turns = []
    tutor._readback_mode = False
    advanced: list[bool] = []

    async def run_db(work):
        return work()

    tutor._run_db = run_db  # type: ignore[method-assign]

    async def speak(text, **kwargs):
        tutor.spoken.append((text, kwargs.get("echo_reference", True)))
        if kwargs.get("reveal"):
            tutor.revealed.append(text)

    tutor.speak = speak  # type: ignore[method-assign]
    tutor._close_and_advance = lambda *args, **kwargs: advanced.append(True)

    async def advance(*args, **kwargs):
        advanced.append(True)

    tutor._advance = advance  # type: ignore[method-assign]

    asyncio.run(tutor._coach_on_silence_body())

    assert tutor.spoken == [("Plants make food.", False)]
    assert tutor.revealed == ["Plants make food."]
    assert [payload["type"] for payload in tutor.sent] == ["answer.reveal"]
    assert tutor.sent[0]["mode"] == "say"
    assert advanced == []
    assert tutor._readback_mode is True
    assert tutor._awaiting_echo is True
    assert tutor._coach_steps[question.id] == 3


def test_apply_student_turn_propagates_explicit_help():
    """The real grading step exposes the point it modelled."""
    tutor = _tutor()
    question = _seeded_question("hi")
    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    progress = QuestionProgress(
        id="prg-test",
        session_id="ses-test",
        question_id=question.id,
        stage="collect",
        attempts=0,
        landed_labels=[],
        missing_labels=labels,
        complete=False,
    )
    tutor.session = SimpleNamespace(
        id="ses-test", status="active", language="hi"
    )
    tutor.index = 0
    tutor.questions = [question]
    tutor._pending_turns = []
    tutor._pending_obs = []
    tutor._coach_steps = {question.id: 0}
    tutor._last_student_text = ""
    tutor._nudge_key = None
    tutor._nudge_at = 0.0
    tutor._awaiting_echo = False

    result, _ = TutorProcessor._apply_student_turn(
        tutor, question, progress, "मुझे नहीं पता", "typed"
    )

    assert result.meta["coach_reason"] == "explicit_help"
    assert result.meta["model_chunk"] == labels[0]
    assert "awaiting_echo" not in result.meta
    assert tutor._awaiting_echo is False
    assert progress.landed_labels == []


def test_pause_nudge_reads_the_whole_turn(monkeypatch):
    """A short live tail must not hide the answer already committed."""
    tutor = _tutor()
    question = _seeded_question("hi")
    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    progress = QuestionProgress(
        id="prg-test",
        session_id="ses-test",
        question_id=question.id,
        stage="collect",
        attempts=1,
        landed_labels=[],
        missing_labels=labels,
        complete=False,
    )
    tutor.session = SimpleNamespace(
        id="ses-test", status="active", language="hi"
    )
    tutor.index = 0
    tutor.questions = [question]
    tutor.progress = {question.id: progress}
    tutor._pending_turns = []
    tutor._pending_obs = []
    tutor._coach_question_id = question.id
    tutor._coach_steps = {question.id: 0}
    tutor._last_coach_at = 0.0
    tutor._last_coach_line = ""
    tutor._said_lines = set()
    tutor._nudge_key = None
    tutor._nudge_at = 0.0
    tutor._pending_timer = None
    tutor._last_interim_at = time.monotonic()
    tutor._pending_stt = " ".join(labels)
    tutor._last_interim = "and"
    tutor._vad_speaking = False
    tutor.stt_provider = "deepgram"

    async def speak(text, *, parts=None, echo_reference=True, pause_s=0.0):
        tutor.spoken.append(text)

    tutor.speak = speak  # type: ignore[method-assign]

    async def run_db(work):
        return work()

    tutor._run_db = run_db  # type: ignore[method-assign]

    class _Settings:
        pause_nudge_min_words = 3
        pause_nudge_cooldown_s = 0.0
        semantic_grader_timeout_s = 0.9

    monkeypatch.setattr(
        "app.tutor.engine.tutor_processor.get_settings", lambda: _Settings()
    )

    asyncio.run(TutorProcessor._run_pause_nudge_body(tutor, "and"))

    assert tutor.spoken == []


def test_apply_student_turn_escalates_after_a_named_nudge():
    """If the pause nudge just named the point, do not ask its cue next."""
    tutor = _tutor()
    question = _seeded_question("hi")
    labels = [str(chunk["label"]) for chunk in question.recall_chunks]
    progress = QuestionProgress(
        id="prg-test",
        session_id="ses-test",
        question_id=question.id,
        stage="collect",
        attempts=1,
        landed_labels=labels[1:],
        missing_labels=[labels[0]],
        complete=False,
    )
    tutor.session = SimpleNamespace(
        id="ses-test", status="active", language="hi"
    )
    tutor.index = 0
    tutor.questions = [question]
    tutor._pending_turns = []
    tutor._pending_obs = []
    tutor._coach_steps = {question.id: 0}
    tutor._last_student_text = ""
    tutor._nudge_key = (labels[0], len(labels[1:]))
    tutor._nudge_at = time.monotonic()
    tutor._awaiting_echo = False

    result, _ = TutorProcessor._apply_student_turn(
        tutor, question, progress, "कहानी में एक बच्चा है", "typed"
    )

    assert result.meta["coach_step"] == 3
    assert "awaiting_echo" not in result.meta
    assert result.advance is True
    assert result.assistant_text == question.expected_answer
    assert "?" not in result.assistant_text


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
