from __future__ import annotations

from types import SimpleNamespace

from app.seed import HINDI_QUESTIONS, MARATHI_QUESTIONS, QUESTIONS
from app.tutor.pedagogy.coaching import (
    BANNED_PHRASES,
    MAX_LINE_WORDS,
    advance_message,
    continuation_span,
    copy_for,
    copy_violations,
    decide,
    find_repetition,
    fixed_lines,
    is_explicit_help,
    is_next_request,
    is_stop_request,
    is_too_short,
    nudge_budget,
    silence_may_advance,
)
from app.tutor.pedagogy.grading import evaluate_answer, silence_message
from app.tutor.text_utils import count_words, natural_list

PHOTOSYNTHESIS = QUESTIONS[0]
PHOTO_PROMPT = "What is photosynthesis?"
PHOTO_OPENING = "Photosynthesis is the process in which green"


def question(data: dict = PHOTOSYNTHESIS) -> SimpleNamespace:
    return SimpleNamespace(
        id=data["id"],
        prompt=data["prompt"],
        prompt_hi=data.get("prompt_hi"),
        prompt_hinglish=data.get("prompt_hinglish"),
        prompt_mr=data.get("prompt_mr"),
        follow_up=data.get("follow_up"),
        expected_answer=data["expected_answer"],
        recall_chunks=data["recall_chunks"],
        traps=data["traps"],
    )


def labels(data: dict = PHOTOSYNTHESIS) -> list[str]:
    return [chunk["label"] for chunk in data["recall_chunks"]]


def test_every_spoken_point_is_part_of_the_model_answer():
    """Correction copy must never add words the child did not hear."""
    for group in (QUESTIONS, HINDI_QUESTIONS, MARATHI_QUESTIONS):
        for data in group:
            answer = data["expected_answer"].casefold()
            for chunk in data["recall_chunks"]:
                spoken = str(chunk.get("spoken") or "").casefold()
                if spoken:
                    assert spoken in answer, (data["id"], chunk["spoken"])


def test_every_displayed_point_is_part_of_the_model_answer():
    """Learn/reveal points are answer words, not conceptual grader labels."""
    from app.tutor.pedagogy.question_content import display_points
    from app.tutor.text_utils import normalize

    for group in (QUESTIONS, HINDI_QUESTIONS, MARATHI_QUESTIONS):
        for data in group:
            q = question(data)
            answer = normalize(data["expected_answer"])
            for point in display_points(q):
                assert normalize(point) in answer, (data["id"], point)
    assert "plants make their own food" not in display_points(question())


# --- signals ---------------------------------------------------------------


def test_a_partial_answer_without_heard_words_gets_the_prompt_not_a_point():
    q = question()
    landed = ["plants make their own food", "uses sunlight", "takes in carbon dioxide"]
    decision = decide(
        q,
        landed=landed,
        missing=[label for label in labels() if label not in landed],
        stage="collect",
        step=0,
    )
    # Ordinary help never feeds a bare point label or the model answer.
    assert decision.text == PHOTO_PROMPT
    assert decision.text != q.expected_answer
    assert decision.step == 1
    assert not decision.awaiting_echo
    assert decision.advance is False


def test_nothing_landed_gets_the_prompt_not_the_first_point():
    q = question()
    decision = decide(q, landed=[], missing=labels(), stage="collect", step=0)
    assert decision.text == PHOTO_PROMPT
    assert decision.text != q.expected_answer
    assert decision.step == 1


def test_three_shared_assists_then_the_model_answer():
    q = question()
    missing = labels()
    assert nudge_budget(missing) == 3

    first = decide(q, landed=[], missing=missing, stage="collect", step=0, heard="blue sky")
    second = decide(
        q, landed=[], missing=missing, stage="collect", step=first.step, heard="blue sky"
    )
    third = decide(
        q, landed=[], missing=missing, stage="collect", step=second.step, heard="blue sky"
    )
    capped = decide(
        q, landed=[], missing=missing, stage="collect", step=third.step, heard="blue sky"
    )

    assert first.text == PHOTO_PROMPT
    assert first.step == 1
    assert first.advance is False
    assert second.text == PHOTO_OPENING
    assert second.step == 2
    assert third.text == PHOTO_PROMPT
    assert third.step == 3
    assert third.advance is False
    # The cap is checked before any continuation and closes for practice.
    assert capped.advance is True
    assert capped.step == 3
    assert capped.chunk == ""
    assert capped.text == q.expected_answer

    # Landing a point never resets the count: step 2 spends the last assist.
    landed_more = decide(
        q, landed=labels()[:3], missing=missing[3:], stage="collect", step=2, heard="blue sky"
    )
    assert landed_more.text == PHOTO_PROMPT
    assert landed_more.step == 3
    assert landed_more.advance is False


def test_off_track_stall_ladder_is_prompt_opening_prompt_then_cap():
    q = question()
    missing = labels()
    step0 = decide(q, landed=[], missing=missing, stage="collect", step=0, heard="blue sky")
    step1 = decide(
        q, landed=[], missing=missing, stage="collect", step=step0.step, heard="blue sky"
    )
    step2 = decide(
        q, landed=[], missing=missing, stage="collect", step=step1.step, heard="blue sky"
    )
    capped = decide(
        q, landed=[], missing=missing, stage="collect", step=step2.step, heard="blue sky"
    )
    assert step0.text == PHOTO_PROMPT
    assert step1.text == PHOTO_OPENING
    assert step2.text == PHOTO_PROMPT
    assert capped.advance is True
    assert capped.text == q.expected_answer
    assert decide(q, landed=[], missing=missing, stage="collect", step=0).text == PHOTO_PROMPT
    assert decide(q, landed=[], missing=missing, stage="collect", step=1).text == PHOTO_OPENING


def test_a_truncated_stomata_turn_ends_with_the_model_answer():
    """The exact q3 ASR prefix: gas exchange is implied, the rest is modeled."""
    data = next(q for q in QUESTIONS if q["id"] == "q-stomata")
    q = question(data)
    heard = "Stomata are tiny pores on leaves. They let carbon dioxide in, and oxygen and"

    result = evaluate_answer(q, heard, landed=[], stage="ask", attempts=0)
    # The prefix stops before "out", so the gas-exchange umbrella is not
    # implied yet. The point is that the ladder must close on the full answer.
    assert "gas exchange" in result.missing
    assert "releases water vapour" in result.missing

    for _ in range(6):
        if result.advance:
            break
        result = evaluate_answer(
            q,
            heard,
            landed=result.landed,
            stage=result.stage,
            attempts=result.meta["attempts"],
            coach_step=result.meta["coach_step"],
            chunk_states=result.chunk_states,
        )

    assert result.advance is True
    assert result.completion is not None
    assert result.completion.answer == q.expected_answer


def test_nudge_budget_is_the_shared_constant():
    assert nudge_budget([]) == 3
    assert nudge_budget(["one"]) == 3
    assert nudge_budget(["one", "two"]) == 3
    assert nudge_budget(["one", "two", "three"]) == 3
    assert nudge_budget(["one", "two", "three", "four"]) == 3
    assert nudge_budget(["a", "b", "c", "d", "e", "f", "g", "h"]) == 3
    assert nudge_budget() == 3


def test_budget_does_not_shrink_after_the_child_lands_points():
    q = question()
    all_labels = labels()
    landed = all_labels[:4]
    remaining = all_labels[4:]
    assert nudge_budget(remaining) == 3

    first = decide(q, landed=landed, missing=remaining, stage="collect", step=0, heard="blue sky")
    assert first.text == PHOTO_PROMPT
    assert first.step == 1
    second = decide(
        q, landed=landed, missing=remaining, stage="collect", step=first.step, heard="blue sky"
    )
    assert second.text == PHOTO_OPENING
    assert second.step == 2
    third = decide(
        q, landed=landed, missing=remaining, stage="collect", step=second.step, heard="blue sky"
    )
    assert third.text == PHOTO_PROMPT
    assert third.step == 3
    assert third.advance is False
    model = decide(
        q, landed=landed, missing=remaining, stage="collect", step=third.step, heard="blue sky"
    )
    assert model.step == 3
    assert model.chunk == ""
    assert model.advance is True
    assert model.text == q.expected_answer


def test_explicit_help_models_a_complete_model_sentence():
    q = question()
    result = evaluate_answer(
        q,
        "I don't know",
        landed=[],
        stage="ask",
        attempts=0,
        coach_step=0,
    )
    assert result.meta["coach_reason"] == "explicit_help"
    assert result.meta["coach_step"] == 0
    assert result.meta["model_chunk"] == labels()[0]
    assert "awaiting_echo" not in result.meta
    assert result.assistant_text == q.expected_answer


def test_capped_ladder_models_the_full_answer_and_closes():
    q = question()
    decision = decide(q, landed=[], missing=labels(), stage="collect", step=nudge_budget(labels()))
    # The ladder must end on the model answer, never another bare label.
    assert decision.advance is True
    assert decision.awaiting_echo is False
    assert decision.chunk == ""
    assert decision.text == q.expected_answer
    assert "?" not in decision.text


def test_explicit_help_after_a_partial_models_a_complete_sentence():
    """Saying "I don't know" part-way through must not restart the answer."""
    q = question()
    result = evaluate_answer(
        q,
        "I don't know",
        landed=["uses sunlight"],
        stage="collect",
        attempts=1,
    )
    assert result.assistant_text == q.expected_answer
    assert result.meta["model_chunk"] == labels()[0]
    assert "awaiting_echo" not in result.meta
    assert result.meta["coach_reason"] == "explicit_help"
    assert result.advance is True
    assert result.completion is not None
    assert result.completion.answer == q.expected_answer


def test_a_two_word_fragment_gets_the_prompt_and_spends_an_assist():
    q = question()
    result = evaluate_answer(
        q,
        "blue sky",
        landed=[],
        stage="ask",
        attempts=0,
        coach_step=0,
    )
    assert result.meta["coach_step"] == 1
    assert result.meta.get("coach_reason") == "stalled"
    assert result.stage == "collect"
    assert result.advance is False
    assert result.assistant_text == PHOTO_PROMPT
    assert result.assistant_text != q.expected_answer
    assert count_words(result.assistant_text) <= MAX_LINE_WORDS


def test_a_prefix_of_the_expected_answer_gets_the_next_words():
    q = question()
    heard = "Photosynthesis is the process"
    result = evaluate_answer(q, heard, landed=[], stage="ask", attempts=0)
    assert result.assistant_text == "the process in which green plants"
    assert result.landed == []


def test_a_pause_with_a_filler_still_gets_the_next_words():
    """A live "uh, in which" pause must not fall back to the full answer."""
    q = question()
    heard = "Photosynthesis is the process, uh, in which"
    result = evaluate_answer(q, heard, landed=[], stage="ask", attempts=0)
    assert result.assistant_text == "the process in which green plants"
    assert result.assistant_text != q.expected_answer


def test_an_opening_with_a_filler_still_continues():
    """Filler after the opening is still on the answer track."""
    q = question()
    heard = "Photosynthesis is the process, uh, I think"
    result = evaluate_answer(q, heard, landed=[], stage="collect", attempts=0)
    assert result.assistant_text == "the process in which green plants"
    assert result.assistant_text != q.expected_answer
    assert count_words(result.assistant_text) <= MAX_LINE_WORDS


def test_a_longer_prefix_continues_even_after_a_point_lands():
    q = question()
    heard = "Photosynthesis is the process in which green plants use sunlight"
    result = evaluate_answer(q, heard, landed=[], stage="collect", attempts=0)
    assert "uses sunlight" in result.landed
    assert result.assistant_text == "use sunlight, carbon dioxide"


def test_a_paused_prefix_gets_the_next_words():
    q = question()
    heard = "Photosynthesis is the process"
    line = decide(q, landed=[], missing=labels(), stage="collect", step=0, heard=heard).text
    assert line == "the process in which green plants"


def test_a_filler_inside_the_prefix_does_not_break_the_continuation():
    """An inserted filler is the child's glue, not a deviation."""
    q = question()
    line = decide(
        q,
        landed=[],
        missing=labels(),
        stage="collect",
        step=0,
        heard="Photosynthesis is, like, the process",
    ).text
    assert line == "the process in which green plants"


def test_a_skipped_word_of_glue_does_not_derail_the_continuation():
    """The child who drops "in which" is still reciting the same answer."""
    q = question()
    heard = "Photosynthesis is the process green plants use sunlight"
    result = evaluate_answer(q, heard, landed=[], stage="collect", attempts=0)
    assert result.assistant_text == "use sunlight, carbon dioxide"


def test_a_stopped_answer_continues_with_the_next_sentence_only():
    data = next(q for q in QUESTIONS if q["id"] == "q-stomata")
    q = question(data)
    span = continuation_span(q, "Stomata are tiny pores on leaves.")
    assert span is not None
    assert span.text == "They allow gas"
    assert span.start == 6
    assert span.end == 9
    assert "." not in span.text


def test_a_reliable_later_fragment_continues():
    q = question()
    line = decide(
        q,
        landed=[],
        missing=labels(),
        stage="collect",
        step=0,
        heard="green plants use sunlight",
    ).text
    assert line == "use sunlight, carbon dioxide"


def test_near_end_prefix_continues_instead_of_reasking():
    # Regression (13 Dec incident): a correct prefix reaching the last
    # clause must continue from the overlap, even with a wrong tail after
    # it, instead of falling back to the full prompt.
    q = question()
    heard = (
        "Photosynthesis is the process in which green plants use sunlight, "
        "carbon dioxide and water to make their own food. "
        "You send, like, carbon dioxide and water."
    )

    decision = decide(
        q, landed=labels()[:4], missing=labels()[4:], stage="collect", step=0, heard=heard
    )

    assert decision.text == "own food, which is glucose, and release oxygen."
    assert decision.text != PHOTO_PROMPT
    assert decision.step == 1


def test_scattered_landed_points_cue_the_first_missing_point():
    # Regression (13 Dec audit): a child answering in their own words lands
    # chunks in grading while the strict frontier fails; decide() must cue
    # the first missing point, not re-ask the whole question.
    q = question()
    landed = ["uses sunlight", "releases oxygen"]
    missing = [label for label in labels() if label not in landed]

    decision = decide(
        q, landed=landed, missing=missing, stage="collect", step=0, heard="sunlight and oxygen"
    )

    assert decision.text == "Make their own food."
    assert decision.text != PHOTO_PROMPT
    assert decision.chunk == "plants make their own food"
    assert decision.step == 1

    evaluated = evaluate_answer(
        q, "sunlight and oxygen", landed=[], stage="collect", attempts=0, coach_step=0
    )
    assert evaluated.assistant_text == "Make their own food."
    assert evaluated.landed == landed


def test_list_answer_cues_the_single_missing_point():
    q = question()
    landed = [label for label in labels() if "carbon" not in label]

    decision = decide(
        q,
        landed=landed,
        missing=[label for label in labels() if label not in landed],
        stage="collect",
        step=0,
        heard="Plants make food sunlight water glucose oxygen",
    )

    assert decision.text == "Carbon dioxide."
    assert decision.chunk == "takes in carbon dioxide"
    assert decision.step == 1


def test_repeated_landed_prefix_cues_missing_point_not_prompt():
    q = question()
    landed = ["uses sunlight"]

    decision = decide(
        q,
        landed=landed,
        missing=[label for label in labels() if label not in landed],
        stage="collect",
        step=2,
        repeated="green plants use sunlight",
        heard="Photosynthesis is the process in which green plants use sunlight",
    )

    assert decision.text == "Make their own food."
    assert decision.text != PHOTO_PROMPT
    assert decision.step == 3
    assert decision.reason == "repeated"


def test_landed_points_never_reset_the_assistance_count():
    q = question()
    # Before any assistance, a newly said point is independent mastery.
    clean = evaluate_answer(
        q, "Plants use sunlight.", landed=[], stage="collect", attempts=0, coach_step=0
    )
    assert clean.landed == ["uses sunlight"]
    assert clean.chunk_states["uses sunlight"] == "correct"
    assert clean.meta["coach_step"] == 1
    assert clean.assistant_text == "use sunlight, carbon dioxide"
    assert clean.advance is False

    # After assistance, the same new point is only covered, and the count
    # keeps rising from where it was instead of resetting.
    assisted = evaluate_answer(
        q, "Plants use sunlight.", landed=[], stage="collect", attempts=2, coach_step=2
    )
    assert assisted.landed == []
    assert assisted.chunk_states["uses sunlight"] == "assisted"
    assert assisted.meta["coach_step"] == 3
    assert assisted.assistant_text == "use sunlight, carbon dioxide"
    assert assisted.advance is False


# --- repetition ------------------------------------------------------------


def test_repetition_catches_a_stuttered_word():
    assert find_repetition("the the leaf makes food") == "that"
    assert find_repetition("plants plants use sunlight") == "plants"


def test_repetition_catches_a_word_three_times_in_one_turn():
    assert find_repetition("sunlight sunlight sunlight makes food") == "sunlight"


def test_repetition_catches_the_same_sentence_twice():
    sentence = "photosynthesis is when plants use sunlight and water"
    assert find_repetition(sentence, sentence) is not None


def test_a_repeat_cues_the_missing_point_then_the_cap_closes_for_practice():
    # A verbatim repeat of a landed answer cues the first missing point
    # (13 Dec audit: restart-from-prompt discarded credit already earned);
    # the cap still closes for practice after the shared budget.
    q = question()
    sentence = "plants use sunlight to make food"
    landed = ["plants make their own food", "uses sunlight", "makes glucose or food"]
    repeat = evaluate_answer(
        q,
        sentence,
        landed=landed,
        stage="collect",
        attempts=1,
        coach_step=0,
        previous_text=sentence,
    )
    assert repeat.meta["coach_reason"] == "repeated"
    assert repeat.assistant_text == "Carbon dioxide."
    assert repeat.assistant_text != PHOTO_PROMPT
    assert repeat.assistant_text != q.expected_answer
    assert repeat.meta["coach_step"] == 1
    assert repeat.advance is False

    again = evaluate_answer(
        q,
        sentence,
        landed=repeat.landed,
        stage="collect",
        attempts=2,
        coach_step=repeat.meta["coach_step"],
        previous_text=sentence,
    )
    assert again.assistant_text == "Carbon dioxide."
    assert again.meta["coach_step"] == 2
    assert again.advance is False

    capped = evaluate_answer(
        q,
        sentence,
        landed=again.landed,
        stage="collect",
        attempts=3,
        coach_step=nudge_budget(repeat.missing),
        previous_text=sentence,
    )
    assert capped.advance is True
    assert capped.meta["coach_step"] == 3
    assert capped.assistant_text == q.expected_answer
    assert capped.completion is not None
    assert capped.completion.reason == "practice"


def _drive_ladder(q, heard, *, landed, attempts=0):
    """Walk the stall ladder to its terminal rung and return it.

    Returns ``(terminal_result, lines_before_the_terminal)``. Every line
    before the terminal one must be a point, never the whole answer.
    """
    missing = [c["label"] for c in q.recall_chunks if c["label"] not in landed]
    step = 0
    lines = []
    for turn in range(nudge_budget(missing) + 2):
        result = evaluate_answer(
            q,
            heard,
            landed=landed,
            stage="collect",
            attempts=attempts + turn,
            coach_step=step,
        )
        if result.advance:
            return result, lines
        assert result.assistant_text != q.expected_answer, "spoke the model early"
        assert result.assistant_text in q.expected_answer, result.assistant_text
        lines.append(result.assistant_text)
        step = result.meta["coach_step"]
    raise AssertionError("the ladder never reached the model answer")


def test_an_off_track_answer_closes_for_practice_at_the_shared_cap():
    """Prompt, verdict plus opening, then prompt, then the model answer for practice."""
    q = question()
    landed: list[str] = []
    states: dict[str, str] = {}
    step = 0
    results = []
    for turn in range(4):
        result = evaluate_answer(
            q,
            "blue sky",
            landed=landed,
            stage="collect",
            attempts=turn,
            coach_step=step,
            chunk_states=states,
        )
        results.append(result)
        landed = result.landed
        states = result.chunk_states
        step = result.meta["coach_step"]

    assert [r.assistant_text for r in results[:3]] == [
        PHOTO_PROMPT,
        "That is not the right answer. " + PHOTO_OPENING,
        PHOTO_PROMPT,
    ]
    assert results[1].meta["coach_reason"] == "super_wrong"
    assert [r.meta["coach_step"] for r in results[:3]] == [1, 2, 3]
    assert [r.advance for r in results[:3]] == [False, False, False]
    done = results[3]
    assert done.stage == "complete"
    assert done.advance is True
    assert done.meta["coach_step"] == 3
    assert done.assistant_text == q.expected_answer
    assert done.completion is not None
    assert done.completion.answer == q.expected_answer
    assert done.completion.reason == "practice"


# --- super-wrong verdict ---------------------------------------------------


def test_a_second_wholly_wrong_turn_gets_the_verdict_and_the_opening():
    q = question()
    first = evaluate_answer(
        q, "blue sky", landed=[], stage="collect", attempts=0, coach_step=0
    )
    result = evaluate_answer(
        q,
        "red mango",
        landed=first.landed,
        stage="collect",
        attempts=1,
        coach_step=first.meta["coach_step"],
        previous_text="blue sky",
        chunk_states=first.chunk_states,
    )
    assert result.assistant_text == "That is not the right answer. " + PHOTO_OPENING
    assert result.meta["coach_step"] == 2
    assert result.meta["coach_reason"] == "super_wrong"
    assert result.advance is False
    assert result.complete is False
    assert result.completion is None
    assert result.landed == []
    assert set(result.chunk_states.values()) == {"missing"}


def test_the_verdict_fires_only_on_the_second_off_track_turn():
    q = question()
    landed: list[str] = []
    states: dict[str, str] = {}
    step = 0
    previous_text = ""
    results = []
    for turn, heard in enumerate(["blue sky", "red mango", "green rock", "purple elephant"]):
        result = evaluate_answer(
            q,
            heard,
            landed=landed,
            stage="collect",
            attempts=turn,
            coach_step=step,
            previous_text=previous_text,
            chunk_states=states,
        )
        results.append(result)
        landed = result.landed
        states = result.chunk_states
        step = result.meta["coach_step"]
        previous_text = heard

    assert [r.meta["coach_reason"] for r in results] == [
        "stalled",
        "super_wrong",
        "stalled",
        "capped",
    ]
    assert ["That is not the right answer." in r.assistant_text for r in results] == [
        False,
        True,
        False,
        False,
    ]


def test_the_verdict_stays_silent_for_short_thinking_and_skip_turns():
    q = question()
    for heard in ("I am thinking", "um", "yes", "next question"):
        result = evaluate_answer(
            q,
            heard,
            landed=[],
            stage="collect",
            attempts=1,
            coach_step=1,
            previous_text="blue sky",
        )
        assert result.assistant_text == PHOTO_OPENING, heard
        assert result.meta["coach_reason"] == "stalled", heard
        assert "That is not the right answer." not in result.assistant_text, heard

    continued = evaluate_answer(
        q,
        "green plants explode",
        landed=[],
        stage="collect",
        attempts=1,
        coach_step=1,
        previous_text="blue sky",
    )
    assert continued.assistant_text == "green plants use sunlight,"
    assert "That is not the right answer." not in continued.assistant_text

    landed_gate = evaluate_answer(
        q,
        "blue sky",
        landed=[labels()[0]],
        stage="collect",
        attempts=1,
        coach_step=1,
        previous_text="blue sky",
        chunk_states={labels()[0]: "correct"},
    )
    assert landed_gate.assistant_text == PHOTO_OPENING
    assert "That is not the right answer." not in landed_gate.assistant_text


def test_a_trap_at_step_one_corrects_without_the_verdict():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    result = evaluate_answer(
        question(data),
        "Chlorophyll is the plant's food.",
        landed=[],
        stage="collect",
        attempts=1,
        coach_step=1,
        previous_text="blue sky",
    )
    assert result.trap is not None
    correction = data["traps"][0]["correction"]
    assert f"{correction} Let's try that again." in result.assistant_text
    assert "That is not the right answer." not in result.assistant_text


def test_silence_at_step_one_gets_the_opening_without_the_verdict():
    q = question()
    line = silence_message(q, landed=[], stage="ask", step=1, attempts=1)
    assert line == PHOTO_OPENING
    assert "That is not the right answer." not in line


def test_the_verdict_line_is_spoken_in_every_language():
    cases = (
        ("en", QUESTIONS[0], "blue sky"),
        ("hi", HINDI_QUESTIONS[0], "लाल आम"),
        ("hinglish", QUESTIONS[0], "lal aam"),
        ("mr", MARATHI_QUESTIONS[0], "लाल आंबा"),
    )
    for language, data, heard in cases:
        result = evaluate_answer(
            question(data),
            heard,
            landed=[],
            stage="collect",
            attempts=1,
            coach_step=1,
            language=language,
        )
        verdict = copy_for(language)["not_right_answer"]
        assert result.assistant_text.startswith(verdict + " "), (language, result.assistant_text)
        assert count_words(result.assistant_text) <= MAX_LINE_WORDS, (
            language,
            result.assistant_text,
        )
        assert copy_violations(result.assistant_text) == [], (language, result.assistant_text)
        assert result.meta["coach_reason"] == "super_wrong", (language, result.meta)
        assert verdict in fixed_lines(language), language


# --- no whole-answer retell ------------------------------------------------


def test_a_spent_ladder_closes_even_when_the_child_quotes_a_later_part():
    q = question()
    # Before the budget is spent, a later fragment gets a point, not the model.
    early = evaluate_answer(
        q,
        "Plants use sunlight and water.",
        landed=["plants make their own food", "uses sunlight", "takes in water"],
        stage="collect",
        attempts=1,
        coach_step=0,
    )
    assert early.advance is False
    assert early.assistant_text in q.expected_answer
    assert early.assistant_text != q.expected_answer

    # Once the ladder is spent, the question closes with the model answer.
    done, _lines = _drive_ladder(
        q,
        "Plants use sunlight and water.",
        landed=["plants make their own food", "uses sunlight", "takes in water"],
        attempts=3,
    )
    assert done.advance is True
    assert done.assistant_text == q.expected_answer
    assert "Say the whole answer" not in done.assistant_text


def test_an_old_retell_stage_is_just_another_collect_turn():
    q = question()
    result = evaluate_answer(
        q,
        "It happens in the leaf.",
        landed=[],
        stage="retell",
        attempts=2,
        coach_step=0,
    )
    assert result.stage == "collect"
    assert result.complete is False
    assert result.advance is False
    assert "Say the whole answer" not in result.assistant_text


def test_explicit_help_at_an_old_retell_stage_models_the_full_answer():
    q = question()
    result = evaluate_answer(
        q,
        "I can't remember.",
        landed=[],
        stage="retell",
        attempts=2,
        coach_step=0,
    )
    assert result.stage == "complete"
    assert result.complete is False
    assert result.advance is True
    assert result.meta["coach_reason"] == "explicit_help"
    assert result.assistant_text == q.expected_answer
    assert result.completion is not None
    assert "Say the whole answer" not in result.assistant_text
    assert "?" not in result.assistant_text


def test_explicit_help_wins_over_a_trap_and_still_models():
    """Help plus a wrong guess should model, not bounce into a correction loop."""
    q = question()
    result = evaluate_answer(
        q,
        "I don't know, maybe food from soil",
        landed=[],
        stage="collect",
        attempts=1,
        coach_step=0,
    )
    assert result.trap is None
    assert result.meta["coach_reason"] == "explicit_help"
    assert "awaiting_echo" not in result.meta
    assert result.assistant_text == q.expected_answer
    assert "food from soil" not in result.assistant_text.lower()
    assert "?" not in result.assistant_text


# --- silence ---------------------------------------------------------------


def test_silence_repeats_the_question_then_gives_the_opening():
    q = question()
    # With no attempt yet, repeat the question; at step 1 give the opening
    # words. Silence never feeds a point or models the whole answer.
    first = silence_message(q, landed=[], stage="ask", step=0, attempts=0)
    second = silence_message(q, landed=[], stage="ask", step=1, attempts=1)
    assert first == "What is photosynthesis?"
    assert second == PHOTO_OPENING
    assert second != q.expected_answer


# --- copy ------------------------------------------------------------------


def test_spoken_lines_stay_under_the_word_cap_and_free_of_banned_copy():
    q = question()
    lines = [
        decide(q, landed=[], missing=labels(), stage="collect", step=0).text,
        decide(q, landed=["uses sunlight"], missing=labels()[2:], stage="collect", step=0).text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="collect", step=1).text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="collect", step=2).text,
        decide(
            q,
            landed=["uses sunlight"],
            missing=labels()[1:],
            stage="collect",
            step=0,
            repeated="sunlight",
        ).text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="retell", step=0).text,
        decide(q, landed=[], missing=labels(), stage="collect", step=3).text,
        advance_message(q, missing=labels()[2:]),
    ]
    for line in lines:
        assert line, "a spoken line must not be empty"
        # The cap is for generated nudge lines; the authored model answer is
        # allowed its full length.
        if line != q.expected_answer:
            assert count_words(line) <= MAX_LINE_WORDS, line
        assert copy_violations(line) == [], line

    model = decide(
        q,
        landed=labels()[:2],
        missing=labels()[2:],
        stage="collect",
        step=nudge_budget(labels()[2:]),
    ).text
    # The terminal rung is the authored model answer, not a generated line;
    # the one-breath cap applies to nudges, not to the answer itself.
    assert model == q.expected_answer
    assert "?" not in model


def test_banned_phrases_cover_the_old_silence_copy():
    assert "no rush" in BANNED_PHRASES
    assert copy_violations("No rush. You've got this.") == ["no rush", "you've got this"]
    assert "build it together" in copy_violations("Let's build it together.")


def test_pause_without_heard_words_gives_the_prompt_not_a_point():
    q = question()
    line = decide(
        q, landed=[labels()[0]], missing=labels()[1:], stage="collect", step=0
    ).text
    assert line == PHOTO_PROMPT
    assert line != q.expected_answer
    assert "build it" not in line.lower()


# --- authored data ---------------------------------------------------------


def test_every_seeded_point_has_a_spoken_form():
    for data in QUESTIONS:
        for chunk in data["recall_chunks"]:
            assert chunk.get("spoken"), (data["id"], chunk["label"])


def test_signals_are_cheap_and_explicit():
    assert is_too_short("water") is True
    assert is_too_short("plants use sunlight") is False
    assert is_explicit_help("I don't know") is True
    assert is_explicit_help("yaad nahi") is True
    assert is_explicit_help("मला माहीत नाही") is True
    assert is_explicit_help("मला आठवत नाही") is True
    assert is_explicit_help("plants use sunlight") is False


def test_next_request_is_a_short_skip_phrase():
    for phrase in (
        "next question",
        "Next one, sir.",
        "okay next",
        "skip this",
        "move on",
        "please skip",
        "अगला प्रश्न",
        "आगे बढ़ो",
        "पुढे जा",
    ):
        assert is_next_request(phrase) is True, phrase
    for phrase in (
        "The next step is food.",
        "plants next use sunlight",
        "I am not sure",
    ):
        assert is_next_request(phrase) is False, phrase

    for phrase in (
        "I have no idea",
        "I do not know",
        "I cant remember",
        "no idea",
        "not sure",
        "mujhe nahi malum",
        "mujhe pata nahi",
        "mujhe malum nahi",
        "bhool gaya",
        "forgot",
        "pata nahi",
        "pata nahi hai",
        "pata nahi yaar",
        "yaad nahi yaar",
        "bhool gaya yaar",
        "मुझे नहीं मालूम",
        "मुझे पता नहीं",
        "मुझे मालूम नहीं",
        "पता नहीं है",
        "कुछ समझ नहीं आया यार",
        "माहित नाही",
        "माहित नाही हो",
        "मला ठाऊक नाही",
        "मला नाही माहित",
        "आठवत नाही गं",
        "विसरले",
    ):
        assert is_explicit_help(phrase) is True, phrase


def test_third_person_narration_is_not_mistaken_for_help():
    """Bare forms are help only when they are the whole turn, not a clause."""
    for phrase in (
        "भुलूला पोहता येत नाही",
        "भुलू भीती विसरले",
        "उसे तैरना नहीं आता",
        "उसको पता नहीं",
        "she forgot the way home",
        "she had no idea",
        "the villagers don't know",
        "he was not sure",
        "they don't know",
        "usko pata nahi",
        "he forgot his fear",
    ):
        assert is_explicit_help(phrase) is False, phrase


def test_a_repeated_answer_gets_the_prompt_not_a_point():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    q = question(data)
    line = decide(
        q,
        landed=[],
        missing=[chunk["label"] for chunk in data["recall_chunks"]],
        stage="collect",
        step=0,
        repeated="chlorophyll",
    ).text
    assert line == "What is chlorophyll and why is it important?"
    assert line != q.expected_answer


def test_explicit_help_says_the_point_in_the_chapter_language():
    cases = (
        (next(q for q in HINDI_QUESTIONS if q["id"] == "q-hindi-eidgah-chimta"), "hi"),
        (next(q for q in MARATHI_QUESTIONS if q["id"] == "q-marathi-bhitra-fear"), "mr"),
    )
    for data, language in cases:
        q = question(data)
        result = evaluate_answer(
            q,
            "I don't know",
            landed=[],
            stage="collect",
            attempts=0,
            language=language,
        )
        assert result.assistant_text == q.expected_answer, (
            language,
            result.assistant_text,
        )
        assert "Say it with me" not in result.assistant_text
        assert result.meta["model_chunk"] == data["recall_chunks"][0]["label"]


def test_a_completed_recitation_succeeds_in_the_chapter_language():
    import re

    cases = (
        (
            next(q for q in HINDI_QUESTIONS if q["id"] == "q-hindi-eidgah-chimta"),
            "hi",
            "सही है — आपने पूरा समझाया।",
        ),
        (
            next(q for q in MARATHI_QUESTIONS if q["id"] == "q-marathi-bhitra-rain"),
            "mr",
            "बरोबर — तुम्ही पूर्ण समजावून सांगितले।",
        ),
    )
    for data, language, expected_complete in cases:
        q = question(data)
        result = evaluate_answer(
            q,
            q.expected_answer,
            landed=[],
            stage="collect",
            attempts=0,
            language=language,
        )
        assert result.stage == "complete", (language, result.stage)
        assert result.complete is True, (language, result.complete)
        assert result.assistant_text == expected_complete, (language, result.assistant_text)
        assert result.completion is not None
        assert result.completion.reason == "complete"
        assert not re.search(r"[A-Za-z]{3,}", result.assistant_text)


def test_a_correct_chimta_answer_is_not_a_trap():
    """The Hindi trap must not fire on the correct answer's shared words."""
    data = next(q for q in HINDI_QUESTIONS if q["id"] == "q-hindi-eidgah-chimta")
    q = question(data)
    result = evaluate_answer(
        q,
        data["expected_answer"],
        landed=[],
        stage="collect",
        attempts=0,
        language="hi",
    )
    assert result.trap is None
    assert result.landed == [chunk["label"] for chunk in data["recall_chunks"]]
    assert "खिलौना" not in result.assistant_text

    wrong = evaluate_answer(
        q,
        "हामिद ने खिलौना खरीदा",
        landed=[],
        stage="collect",
        attempts=0,
        language="hi",
    )
    assert wrong.trap is not None


def test_a_correct_chlorophyll_answer_is_not_a_trap():
    """The reported session: "chlorophyll ... create food" was called "food"."""
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    result = evaluate_answer(
        question(data),
        (
            "Okay. So chlorophyll is a green pigment of the plant, and it's "
            "important because it's used to capture sunlight and create food."
        ),
        landed=[],
        stage="collect",
        attempts=0,
    )
    assert result.trap is None
    assert "not food" not in result.assistant_text.lower()


def test_a_negated_chlorophyll_claim_is_not_the_trap():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    result = evaluate_answer(
        question(data),
        (
            "Chlorophyll is not food. It is the green pigment in the chloroplasts "
            "that traps sunlight."
        ),
        landed=[],
        stage="collect",
        attempts=0,
    )
    assert result.trap is None


def test_the_chlorophyll_misconception_still_fires():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    result = evaluate_answer(
        question(data),
        "Chlorophyll is the plant's food.",
        landed=[],
        stage="collect",
        attempts=0,
    )
    assert result.trap is not None


def test_trap_correction_is_spoken_in_the_chapter_language():
    data = next(q for q in HINDI_QUESTIONS if q["id"] == "q-hindi-eidgah-chimta")
    result = evaluate_answer(
        question(data),
        "हामिद ने अपने लिए खिलौना खरीदा",
        landed=[],
        stage="collect",
        attempts=0,
        language="hi",
    )
    assert result.trap is not None
    assert "Let's try that again" not in result.assistant_text
    assert "चलो फिर से कोशिश करें" in result.assistant_text


def test_natural_list_uses_the_chapter_language_conjunction():
    assert natural_list(["चिमटा", "दीया"], "hi") == "चिमटा और दीया"
    assert natural_list(["चिमटा", "दीया"], "mr") == "चिमटा आणि दीया"
    assert natural_list(["sunlight", "water"], "en") == "sunlight and water"


def test_ordinary_help_is_the_prompt_never_a_point():
    """Across every authored question: prompt off-track, model only at the cap."""
    fields = {
        "en": "prompt",
        "hinglish": "prompt_hinglish",
        "hi": "prompt_hi",
        "mr": "prompt_mr",
    }
    for group, language in (
        (QUESTIONS, "en"),
        (QUESTIONS, "hinglish"),
        (HINDI_QUESTIONS, "hi"),
        (MARATHI_QUESTIONS, "mr"),
    ):
        prompt_field = fields[language]
        for data in group:
            q = question(data)
            all_labels = [chunk["label"] for chunk in data["recall_chunks"]]
            expected_prompt = data.get(prompt_field) or data.get("prompt") or ""
            expected_off_track = expected_prompt
            for chunk in data["recall_chunks"]:
                spoken = chunk.get("spoken") or ""
                if not spoken:
                    continue
                landed = [label for label in all_labels if label != chunk["label"]]
                if not landed:
                    landed = ["__partial__"]
                name = decide(
                    q,
                    landed=landed,
                    missing=[chunk["label"]],
                    stage="collect",
                    step=0,
                    language=language,
                ).text
                assert name == expected_off_track, (data["id"], "off-track help", name)

                model = decide(
                    q,
                    landed=landed,
                    missing=[chunk["label"]],
                    stage="collect",
                    step=nudge_budget([chunk["label"]]),
                    language=language,
                ).text
                assert model == q.expected_answer, (
                    data["id"],
                    "terminal rung is not the model answer",
                    model,
                )
                assert "?" not in model, (data["id"], "model asked a question", model)

                repeated = decide(
                    q,
                    landed=landed,
                    missing=[chunk["label"]],
                    stage="collect",
                    step=0,
                    language=language,
                    repeated=spoken,
                ).text
                assert repeated == expected_off_track, (
                    data["id"],
                    "repeat help",
                    repeated,
                )
                assert repeated != q.expected_answer, (
                    data["id"],
                    "repeat read the whole answer",
                    repeated,
                )
                opening = decide(
                    q,
                    landed=[],
                    missing=[chunk["label"]],
                    stage="collect",
                    step=0,
                    language=language,
                    reason="silence",
                    attempts=0,
                ).text
                assert opening == expected_prompt, (
                    data["id"],
                    "silent opening lost the question",
                    opening,
                )


def test_hindi_and_marathi_coaching_lines_are_not_english():
    import re

    cases = (
        (
            next(q for q in HINDI_QUESTIONS if q["id"] == "q-hindi-eidgah-chimta"),
            "hi",
            "मुझे नहीं पता",
        ),
        (
            next(q for q in MARATHI_QUESTIONS if q["id"] == "q-marathi-bhitra-fear"),
            "mr",
            "मला माहीत नाही",
        ),
    )
    for data, language, help_text in cases:
        q = question(data)
        labels_ = [chunk["label"] for chunk in data["recall_chunks"]]
        lines = [
            decide(q, landed=[], missing=labels_, stage="collect", step=0, language=language).text,
            decide(q, landed=[], missing=labels_, stage="collect", step=1, language=language).text,
            decide(q, landed=[], missing=labels_, stage="collect", step=2, language=language).text,
            decide(
                q,
                landed=labels_[1:],
                missing=labels_[:1],
                stage="collect",
                step=0,
                language=language,
            ).text,
            decide(
                q,
                landed=labels_[1:],
                missing=labels_[:1],
                stage="collect",
                step=0,
                language=language,
                repeated=labels_[0],
            ).text,
            evaluate_answer(
                q,
                help_text,
                landed=[],
                stage="collect",
                attempts=0,
                language=language,
            ).assistant_text,
            decide(
                q,
                landed=labels_[1:],
                missing=labels_[:1],
                stage="collect",
                step=3,
                language=language,
            ).text,
            decide(
                q,
                landed=labels_[1:],
                missing=labels_[:1],
                stage="retell",
                step=0,
                language=language,
            ).text,
            decide(
                q,
                landed=labels_[1:],
                missing=labels_[:1],
                stage="retell",
                step=1,
                language=language,
            ).text,
            advance_message(q, missing=labels_[:2], language=language),
            decide(
                q,
                landed=labels_[1:],
                missing=labels_[:1],
                stage="collect",
                step=0,
                language=language,
            ).text,
            decide(q, landed=[], missing=labels_, stage="collect", step=0, language=language).text,
            copy_for(language)["complete"],
        ]
        for line in lines:
            assert not re.search(r"[A-Za-z]{3,}", line), (data["id"], line)


def test_stop_request_is_not_confused_with_content():
    assert is_stop_request("Can we stop?") is True
    assert is_stop_request("stop") is True
    assert is_stop_request("I want to end the session") is True
    assert is_stop_request("okay, let's finish now") is True
    assert is_stop_request("plants stop growing") is False
    assert is_stop_request("the leaf has stopped making food") is False


def test_silence_alone_cannot_close_a_question():
    assert silence_may_advance(0) is False
    assert silence_may_advance(1) is True


def test_uploaded_chapter_gets_the_prompt():
    """Uploaded chapters: ordinary help is the prompt."""
    chunk = {
        "label": "do not produce light",
        "accepts": ["do not produce light"],
        "spoken": "do not produce light",
    }
    q = SimpleNamespace(
        id="q-upload",
        prompt="What are non-luminous objects?",
        follow_up=None,
        expected_answer="They do not produce light.",
        recall_chunks=[chunk],
        traps=[],
    )

    decision = decide(
        q,
        landed=["non-luminous objects"],
        missing=["do not produce light"],
        stage="collect",
        step=0,
        reason="silence",
    )

    assert decision.text == "What are non-luminous objects?"


def test_the_prompt_is_spoken_as_is_for_a_later_missing_point():
    """Ordinary help is the authored prompt itself, never a point label."""
    chunks = [
        {
            "label": "do not produce light",
            "accepts": [],
            "spoken": "do not produce light",
        },
        {
            "label": "no light of their own",
            "accepts": [],
            "spoken": "no light of their own",
        },
    ]
    q = SimpleNamespace(
        id="q-upload-2",
        prompt="What are non-luminous objects?",
        follow_up=None,
        expected_answer="They do not produce light.",
        recall_chunks=chunks,
        traps=[],
    )
    decision = decide(
        q,
        landed=["do not produce light"],
        missing=["no light of their own"],
        stage="collect",
        step=0,
        reason="silence",
    )
    assert decision.text == "What are non-luminous objects?"
    assert decision.step == 1


def test_every_copy_key_is_reachable():
    """A copy key nobody reads is a silently dead asset."""
    from app.tutor.pedagogy.coaching import copy_for

    expected = {
        "model_chunk",
        "needs_practice",
        "complete",
        "stop",
        "try_again",
        "next_question",
        "not_right_answer",
        "still_there",
    }
    for language in ("en", "hi", "mr", "hinglish"):
        assert set(copy_for(language)) == expected


def test_continuation_span_addresses_the_authored_clause():
    q = SimpleNamespace(
        expected_answer=(
            "Photosynthesis is the process in which green plants use sunlight, "
            "carbon dioxide and water to make their own food."
        )
    )
    span = continuation_span(q, "Photosynthesis is the process")

    assert span is not None
    # Indices address the authored whitespace tokens (the clip's word marks).
    assert span.start == 2
    assert span.end == 8
    assert span.text == "the process in which green plants"


def test_continuation_span_uses_the_model_answer_for_uploaded_chapters():
    q = SimpleNamespace(
        expected_answer="",
        recall_chunks=[
            {"label": "a", "spoken": "plants make food,"},
            {"label": "b", "spoken": "using sunlight"},
        ],
    )
    span = continuation_span(q, "plants make")

    assert span is not None
    assert span.start == 0
    assert span.end == 4
    assert span.text == "plants make food, using"


def test_pause_parts_splits_on_the_devanagari_danda():
    from app.voice.speech_text import pause_parts

    # Hindi and Marathi lines end in "।"; the splitter must see it as a stop.
    assert pause_parts("हा प्रश्न आहे। उत्तर सांगा.") == [
        "हा प्रश्न आहे।",
        "उत्तर सांगा.",
    ]
