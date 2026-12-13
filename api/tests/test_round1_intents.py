"""Round 1 live reliability: off-script intents and semantic fallback.

Mentors use the product off-script. A repeat, a meaning doubt, a go-back or
a pin mid-answer is navigation, not an answer, and a correct paraphrase must
not be graded missing when the semantic fallback credits it.
"""

from __future__ import annotations

import asyncio

import pytest
from factories import seeded_question
from test_conversation_contract import _handler_tutor

from app.seed import QUESTIONS
from app.tutor.engine.tutor_processor import TutorProcessor
from app.tutor.engine import off_script
from app.tutor.pedagogy.coaching import doubt_line
from app.tutor.pedagogy.intents import (
    doubt_term,
    is_back_request,
    is_pin_request,
    is_repeat_request,
)
from app.tutor.pedagogy.grading import evaluate_answer, trap_chunk


@pytest.mark.parametrize(
    ("fn", "text", "expected"),
    [
        (is_repeat_request, "repeat that question", True),
        (is_repeat_request, "please say that again", True),
        (is_repeat_request, "phir se bolo", True),
        (is_repeat_request, "plants repeat this idea daily", False),
        (is_repeat_request, "leaves repeat the process every day now", False),
        (is_repeat_request, "repeat the process of photosynthesis daily", False),
        (is_repeat_request, "phir se plants food banate hain", False),
        (is_repeat_request, "फिर से बताओ", True),
        (is_repeat_request, "दोबारा बोलिए", True),
        (is_repeat_request, "पुन्हा सांगा", True),
        (is_back_request, "go back", True),
        (is_back_request, "previous question please", True),
        (is_back_request, "the plant goes back to the soil", False),
        (is_back_request, "water comes back to the leaf", False),
        (is_back_request, "carbon dioxide go back into leaf", False),
        (is_back_request, "pehle wala hissa chlorophyll hai", False),
        (is_back_request, "pehle wala sawal", True),
        (is_back_request, "पिछले सवाल पर जाओ", True),
        (is_back_request, "मागे जा", True),
        (is_pin_request, "pin this question", True),
        (is_pin_request, "come back to this later", True),
        (is_pin_request, "pinworms live in the soil", False),
        (is_pin_request, "plants pin their roots into soil", False),
        (is_pin_request, "पिन करो", True),
    ],
)
def test_off_script_intent_detectors(fn, text, expected):
    assert fn(text) is expected, text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("what does chlorophyll mean?", "chlorophyll"),
        ("what is the meaning of stomata please", "stomata"),
        ("meaning of stomata", "stomata"),
        ("explain stomata", "stomata"),
        ("explain this", ""),
        ("plants use sunlight and water to make food", None),
        ("how seeds travel far away from the plant", None),
        ("chlorophyll is present in leaves", None),
        ("what plants do is make food from sunlight", None),
        ("मतलब बताओ", ""),
        ("क्लोरोफिल क्या है", "क्लोरोफिल"),
        ("समझाओ क्लोरोफिल", "क्लोरोफिल"),
        ("म्हणजे काय", ""),
    ],
)
def test_doubt_term_extraction(text, expected):
    assert doubt_term(text) == expected, text


def test_doubt_line_cites_the_sentence_carrying_the_term():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    question = seeded_question(data=data)
    line = doubt_line(question, "chlorophyll")
    assert line
    assert "chlorophyll" in line.lower()
    # Grounding: the doubt answer is an authored model-answer sentence.
    assert line in data["expected_answer"]


def test_semantic_labels_upgrade_a_missed_point():
    data = QUESTIONS[0]
    question = seeded_question(data=data)
    label = data["recall_chunks"][0]["label"]
    result = evaluate_answer(
        question,
        "completely unrelated words about something else entirely",
        landed=[],
        stage="collect",
        attempts=0,
        semantic_labels=[label],
    )
    assert label in result.landed
    assert label not in result.missing


def test_semantic_labels_never_upgrade_a_wrong_point():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    question = seeded_question(data=data)
    assert data.get("traps")
    trap = data["traps"][0]
    wrong_label = trap_chunk(question, trap)
    result = evaluate_answer(
        question,
        trap["wrong_claim"],
        landed=[],
        stage="collect",
        attempts=0,
        semantic_labels=[wrong_label] if wrong_label else None,
    )
    assert result.trap is not None
    if wrong_label:
        assert wrong_label in result.missing
        assert wrong_label not in result.landed


def test_formula_spoken_forms_land_their_points():
    data = next(q for q in QUESTIONS if q["id"] == "q-photosynthesis-equation")
    question = seeded_question(data=data)
    result = evaluate_answer(
        question,
        "Six CO2 plus six H2O, in sunlight with chlorophyll, gives "
        "C6H12O6 and six O2",
        landed=[],
        stage="collect",
        attempts=0,
    )
    assert result.trap is None
    assert result.missing == [], result.missing
    result_via_words = evaluate_answer(
        question,
        "The plant takes aitch two o and carbon dioxide",
        landed=[],
        stage="collect",
        attempts=0,
    )
    assert "takes in water" in result_via_words.landed


def test_repeat_intent_replays_prompt_without_grading():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    tutor = _handler_tutor(data)
    asyncio.run(
        TutorProcessor.handle_student_text(tutor, "repeat that question", source="typed")
    )
    progress = tutor.progress[data["id"]]
    assert progress.attempts == 0
    assert tutor.spoken == [tutor.spoken[0]] and tutor.spoken  # prompt re-spoken/asked
    assert any(m["type"] == "transcript.final" for m in tutor.sent)


def test_doubt_intent_answers_and_resumes_without_grading():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    tutor = _handler_tutor(data)
    asyncio.run(
        TutorProcessor.handle_student_text(
            tutor, "what does chlorophyll mean?", source="typed"
        )
    )
    progress = tutor.progress[data["id"]]
    assert progress.attempts == 0
    assert tutor.spoken  # explanation + resumed prompt
    assert any("chlorophyll" in line.lower() for line in tutor.spoken)
    assert [o["kind"] for o in tutor._pending_obs] == ["doubt"]


def _two_question_tutor():
    from types import SimpleNamespace

    from app.database_models import QuestionProgress

    first = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    second = next(q for q in QUESTIONS if q["id"] != first["id"])
    tutor = _handler_tutor(first)
    tutor.questions = [
        seeded_question(data=first, number=1),
        seeded_question(data=second, number=2),
    ]
    tutor.progress = {}
    for data in (first, second):
        q = next(item for item in tutor.questions if item.id == data["id"])
        tutor.progress[q.id] = QuestionProgress(
            id=f"prg-{data['id']}",
            session_id="ses-test",
            question_id=q.id,
            stage="complete",
            attempts=1,
            landed_labels=[],
            missing_labels=[c["label"] for c in q.recall_chunks],
            complete=True,
        )
    tutor._question_ready = asyncio.Event()
    tutor.prefetch = None
    tutor.clip_for = None
    tutor.on_question_start = None
    tutor.db = SimpleNamespace(commit=lambda: None)
    tutor.session.current_question_index = 1
    tutor._advance_after_reveal = None
    tutor._slot_task = None
    tutor._nudge_task = None
    tutor._coach_task = None

    async def finalize() -> None:
        tutor.finalized = True

    tutor.finalize = finalize  # type: ignore[method-assign]
    tutor._pinned_ids = []
    return tutor, first, second


def test_go_back_reopens_previous_question():
    tutor, first, second = _two_question_tutor()
    tutor.index = 1
    tutor.progress[second["id"]].complete = False
    result = asyncio.run(off_script.go_back(tutor))
    assert result is True
    assert tutor.index == 0
    assert tutor.progress[first["id"]].complete is False
    assert tutor.progress[first["id"]].stage == "collect"
    # The abandoned current question stays incomplete, so the normal
    # advance flow will return to it after the revisited one.
    assert tutor.progress[second["id"]].complete is False


def test_pinned_question_is_revisited_at_lesson_end():
    tutor, first, _second = _two_question_tutor()
    tutor.index = 2
    tutor._pinned_ids = [first["id"]]
    asyncio.run(TutorProcessor._advance(tutor, "", advanced=True))
    assert tutor.index == 0
    assert tutor._pinned_ids == []
    assert tutor.progress[first["id"]].complete is False
    assert not getattr(tutor, "finalized", False)


def test_pin_intent_parks_question_without_grading_or_reveal():
    """Pin parks: no attempt graded, no model answer revealed, no read-back."""
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    tutor = _handler_tutor(data)
    tutor._pinned_ids = []
    tutor._slot_task = None
    tutor._nudge_task = None
    asyncio.run(
        TutorProcessor.handle_student_text(tutor, "pin this question", source="typed")
    )
    assert tutor._pinned_ids == [data["id"]]
    assert any(o["kind"] == "pin" for o in tutor._pending_obs)
    progress = tutor.progress[data["id"]]
    assert progress.attempts == 0
    assert progress.complete is False
    assert not any(m["type"] == "answer.reveal" for m in tutor.sent)
    assert data["expected_answer"] not in tutor.spoken


def test_no_seed_answer_or_point_trips_an_intent():
    """False-positive corpus: authored answers/points grade as answers."""
    from app.seed import HINDI_QUESTIONS, MARATHI_QUESTIONS
    from app.tutor.pedagogy.intents import is_intent
    from app.tutor.text_utils import split_sentences

    for data in [*QUESTIONS, *HINDI_QUESTIONS, *MARATHI_QUESTIONS]:
        texts = [data["expected_answer"], *split_sentences(data["expected_answer"])]
        for chunk in data["recall_chunks"]:
            texts.append(str(chunk.get("spoken") or ""))
            texts.append(str(chunk["label"]))
        for text in texts:
            if text.strip():
                assert not is_intent(text), (data["id"], text)


def test_second_pin_is_revisited_after_the_first():
    """C1: completing a revisited pin must reach the next pin, not finalize."""
    tutor, first, second = _two_question_tutor()
    tutor.index = 2
    tutor._pinned_ids = [first["id"], second["id"]]
    asyncio.run(TutorProcessor._advance(tutor, "", advanced=True))
    assert tutor.index == 0
    assert tutor._pinned_ids == [second["id"]]
    # The revisited question is completed and the lesson advances past the
    # remaining (complete) questions to the second pin.
    tutor.progress[first["id"]].complete = True
    tutor.index = 1
    asyncio.run(TutorProcessor._advance(tutor, "", advanced=True))
    assert tutor.index == 1
    assert tutor.progress[second["id"]].complete is False
    assert tutor._pinned_ids == []
    assert not getattr(tutor, "finalized", False)


def test_reopen_resets_spent_budget_state():
    tutor, first, _second = _two_question_tutor()
    progress = tutor.progress[first["id"]]
    progress.chunk_states = {
        c["label"]: "wrong" for c in tutor.questions[0].recall_chunks
    }
    progress.correction_tries = {c["label"]: 2 for c in tutor.questions[0].recall_chunks}
    progress.landed_labels = [tutor.questions[0].recall_chunks[0]["label"]]
    tutor._coach_steps[first["id"]] = 3
    assert tutor._reopen_at(0) is True
    off_script._reset_coach(tutor, first["id"])
    states = progress.chunk_states
    assert states[tutor.questions[0].recall_chunks[0]["label"]] == "correct"
    assert all(v == "missing" for k, v in states.items() if v != "correct")
    assert progress.correction_tries == {}
    assert tutor.coach_step(first["id"]) == 0


def test_duplicate_typed_go_back_walks_back_only_once():
    tutor, first, second = _two_question_tutor()
    tutor.index = 1
    tutor.progress[second["id"]].complete = False
    tutor._slot_task = None
    tutor._nudge_task = None
    asyncio.run(
        TutorProcessor.handle_student_text(tutor, "go back", source="typed")
    )
    assert tutor.index == 0
    spoken_after_first = len(tutor.spoken)
    asyncio.run(
        TutorProcessor.handle_student_text(tutor, "go back", source="typed")
    )
    assert tutor.index == 0
    assert len(tutor.spoken) == spoken_after_first


def test_repeat_during_readback_leaves_readback_mode():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    tutor = _handler_tutor(data)
    tutor._readback_mode = True
    tutor._readback_text = "chlorophyll is the green"
    tutor._readback_target = data["expected_answer"]
    asyncio.run(
        TutorProcessor.handle_student_text(tutor, "repeat that question", source="typed")
    )
    assert tutor._readback_mode is False
    assert tutor._readback_text == ""
    progress = tutor.progress[data["id"]]
    assert progress.attempts == 0
