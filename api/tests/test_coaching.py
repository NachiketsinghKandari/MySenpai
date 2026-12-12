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
    expected_continuation,
    find_repetition,
    is_explicit_help,
    is_next_request,
    is_stop_request,
    is_too_short,
    nudge_budget,
    remaining_message,
    silence_may_advance,
    too_short_message,
)
from app.tutor.pedagogy.grading import evaluate_answer, silence_message
from app.tutor.pedagogy.question_content import prompt_text
from app.tutor.text_utils import count_words, natural_list

PHOTOSYNTHESIS = QUESTIONS[0]


def question(data: dict = PHOTOSYNTHESIS) -> SimpleNamespace:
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


def test_a_partial_answer_gets_a_complete_model_sentence():
    q = question()
    landed = ["plants make their own food", "uses sunlight", "takes in carbon dioxide"]
    decision = decide(
        q,
        landed=landed,
        missing=[label for label in labels() if label not in landed],
        stage="collect",
        step=0,
    )
    # A partial answer is completed with the model's own sentence, not a bare
    # point label.
    assert decision.text == q.expected_answer
    assert "What about" not in decision.text
    assert "You have" not in decision.text
    assert decision.step == 1
    assert not decision.awaiting_echo


def test_nothing_landed_says_a_complete_model_sentence():
    q = question()
    decision = decide(q, landed=[], missing=labels(), stage="collect", step=0)
    # A turn with no landed point is still a deviation: the correction is the
    # model's sentence, not the cue question or a bare label.
    assert decision.text == q.expected_answer
    assert "What do plants make for themselves?" not in decision.text
    assert "You have" not in decision.text


def test_ladder_is_one_rung_per_stalled_turn_until_the_budget_then_the_model():
    q = question()
    missing = labels()
    budget = nudge_budget(missing)
    assert budget == 4

    first = decide(q, landed=[], missing=missing, stage="collect", step=0)
    second = decide(q, landed=[], missing=missing, stage="collect", step=first.step)
    third = decide(q, landed=[], missing=missing, stage="collect", step=second.step)
    fourth = decide(q, landed=[], missing=missing, stage="collect", step=third.step)
    fifth = decide(q, landed=[], missing=missing, stage="collect", step=fourth.step)

    assert first.step == 1
    assert second.step == 2
    assert second.text == q.expected_answer
    assert third.step == 3
    assert third.text == q.expected_answer
    assert fourth.step == 4
    assert fourth.text == q.expected_answer
    assert fifth.step == 5
    assert fifth.awaiting_echo is False
    assert fifth.advance is True
    assert fifth.chunk == ""
    assert fifth.text == q.expected_answer
    assert "?" not in fifth.text


def test_a_truncated_stomata_turn_ends_with_the_model_answer():
    """The exact q3 ASR prefix: gas exchange is implied, the rest is modeled."""
    data = next(q for q in QUESTIONS if q["id"] == "q-stomata")
    q = question(data)
    heard = (
        "Stomata are tiny pores on leaves. "
        "They let carbon dioxide in, and oxygen and"
    )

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


def test_nudge_budget_follows_the_points_still_missing():
    assert nudge_budget([]) == 2
    assert nudge_budget(["one"]) == 2
    assert nudge_budget(["one", "two"]) == 2
    assert nudge_budget(["one", "two", "three"]) == 3
    assert nudge_budget(["one", "two", "three", "four"]) == 4
    # A long question gives the same four nudges, not one per point forever.
    assert nudge_budget(["a", "b", "c", "d", "e", "f", "g", "h"]) == 4


def test_budget_shrinks_after_the_child_lands_points():
    q = question()
    all_labels = labels()
    landed = all_labels[:4]
    remaining = all_labels[4:]
    assert nudge_budget(remaining) == 2

    nudge = decide(
        q, landed=landed, missing=remaining, stage="collect", step=0
    )
    assert nudge.step == 1
    second = decide(
        q, landed=landed, missing=remaining, stage="collect", step=nudge.step
    )
    assert second.step == 2
    model = decide(
        q, landed=landed, missing=remaining, stage="collect", step=second.step
    )
    assert model.step == 3
    assert model.awaiting_echo is False
    assert model.chunk == ""
    assert model.advance is True
    assert model.text == q.expected_answer
    assert "?" not in model.text


def test_the_ladder_rotates_through_the_missing_points():
    data = next(q for q in QUESTIONS if q["id"] == "q-chlorophyll")
    q = question(data)
    missing = [chunk["label"] for chunk in data["recall_chunks"]]
    spoken = [chunk["spoken"] for chunk in data["recall_chunks"]]
    assert nudge_budget(missing) == 4

    for step in range(1, nudge_budget(missing)):
        decision = decide(
            q, landed=[], missing=missing, stage="collect", step=step
        )
        assert spoken[step] in decision.text, (step, decision.text)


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
    decision = decide(
        q, landed=[], missing=labels(), stage="collect", step=nudge_budget(labels())
    )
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
    assert result.completion.ask_repeat is True


def test_a_two_word_fragment_does_not_start_the_ladder():
    q = question()
    result = evaluate_answer(
        q,
        "blue sky",
        landed=[],
        stage="ask",
        attempts=0,
        coach_step=0,
    )
    assert result.meta["coach_step"] == 0
    assert result.meta.get("coach_reason") is None
    # A fragment is still a deviation; it gets the point's own words, never
    # the one-sentence model answer read out in full.
    assert result.stage == "collect"
    assert result.advance is False
    assert result.assistant_text == "make their own food"
    assert result.assistant_text != q.expected_answer
    assert count_words(result.assistant_text) <= MAX_LINE_WORDS


def test_a_prefix_of_the_expected_answer_gets_the_next_words():
    q = question()
    heard = "Photosynthesis is the process"
    result = evaluate_answer(q, heard, landed=[], stage="ask", attempts=0)
    assert result.assistant_text == expected_continuation(q, heard)
    assert result.landed == []


def test_a_pause_with_a_filler_still_gets_the_next_words():
    """A live "uh, in which" pause must not fall back to the full answer."""
    q = question()
    heard = "Photosynthesis is the process, uh, in which"
    result = evaluate_answer(q, heard, landed=[], stage="ask", attempts=0)
    assert result.assistant_text == expected_continuation(q, heard)
    assert result.assistant_text != q.expected_answer


def test_off_track_after_the_opening_gets_a_short_hint():
    """An aside after the opening must not reveal a one-sentence answer."""
    q = question()
    heard = "Photosynthesis is the process, uh, I think"
    result = evaluate_answer(q, heard, landed=[], stage="collect", attempts=0)
    assert result.assistant_text != q.expected_answer
    assert count_words(result.assistant_text) <= MAX_LINE_WORDS


def test_a_longer_prefix_continues_even_after_a_point_lands():
    q = question()
    heard = "Photosynthesis is the process in which green plants use sunlight"
    result = evaluate_answer(q, heard, landed=[], stage="collect", attempts=0)
    assert "uses sunlight" in result.landed
    assert result.assistant_text == expected_continuation(q, heard)


def test_a_paused_prefix_gets_the_next_words():
    q = question()
    heard = "Photosynthesis is the process"
    line = remaining_message(q, landed=[], missing=labels(), heard=heard)
    assert line == expected_continuation(q, heard)


def test_a_filler_inside_the_prefix_does_not_break_the_continuation():
    """An inserted filler is the child's glue, not a deviation."""
    q = question()
    clean = "Photosynthesis is the process"
    line = remaining_message(
        q,
        landed=[],
        missing=labels(),
        heard="Photosynthesis is, like, the process",
    )
    assert line == expected_continuation(q, clean)


def test_a_skipped_word_of_glue_does_not_derail_the_continuation():
    """The child who drops "in which" is still reciting the same answer."""
    q = question()
    heard = "Photosynthesis is the process green plants use sunlight"
    result = evaluate_answer(q, heard, landed=[], stage="collect", attempts=0)
    assert result.assistant_text == expected_continuation(q, heard)


def test_a_stopped_answer_repeats_the_last_three_words():
    data = next(q for q in QUESTIONS if q["id"] == "q-stomata")
    q = question(data)
    span = continuation_span(q, "Stomata are tiny pores on leaves.")
    assert span is not None
    # Three echoed words, then two new content words: "allow gas".
    assert span.text == "Pores on leaves. They allow gas."
    assert span.start == 3


def test_a_later_fragment_returns_to_the_answer_opening():
    q = question()
    line = remaining_message(
        q,
        landed=[],
        missing=labels(),
        heard="green plants make food",
    )
    assert line.startswith("Photosynthesis is the process")
    # The point ladder must not answer this with a chunk phrase.
    assert line not in {chunk["spoken"] for chunk in q.recall_chunks}


def test_a_hindi_continuation_does_not_start_on_a_postposition():
    q = question(HINDI_QUESTIONS[1])
    span = continuation_span(
        q,
        "हामिद ने मेले से चिमटा खरीदा",
        language="hi",
    )
    assert span is not None
    assert span.text.startswith("चिमटा खरीदा")
    assert not span.text.startswith("से")


def test_a_landed_point_resets_the_ladder_and_returns_to_the_answer():
    q = question()
    # The child said a later point out of order. It still lands, the ladder
    # resets, and the tutor takes them back to the start of the answer rather
    # than naming a point phrase.
    result = evaluate_answer(
        q,
        "Plants use sunlight.",
        landed=[],
        stage="collect",
        attempts=2,
        coach_step=2,
    )
    assert result.landed == ["uses sunlight"]
    assert result.meta["coach_step"] == 1
    assert result.assistant_text.startswith("Photosynthesis is the process")


# --- repetition ------------------------------------------------------------


def test_repetition_catches_a_stuttered_word():
    assert find_repetition("the the leaf makes food") == "that"
    assert find_repetition("plants plants use sunlight") == "plants"


def test_repetition_catches_a_word_three_times_in_one_turn():
    assert find_repetition("sunlight sunlight sunlight makes food") == "sunlight"


def test_repetition_catches_the_same_sentence_twice():
    sentence = "photosynthesis is when plants use sunlight and water"
    assert find_repetition(sentence, sentence) is not None


def test_a_repeat_gets_one_line_then_the_next_rung():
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
    assert repeat.assistant_text == "carbon dioxide"
    assert repeat.assistant_text != q.expected_answer
    assert "You said that twice" not in repeat.assistant_text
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
    assert again.assistant_text == "water"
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
    assert capped.assistant_text == q.expected_answer
    assert capped.completion is not None


def test_a_near_complete_single_sentence_answer_closes_with_the_model():
    """The last missing point's model sentence is the whole answer.

    The tutor used to speak that full answer as an ordinary nudge without
    advancing, so no ``answer.reveal`` reached the screen and the next
    identical line was dropped as a duplicate, leaving the question open.
    """
    q = question()
    all_labels = labels()
    result = evaluate_answer(
        q,
        "I think that is almost the whole thing",
        landed=all_labels[:-1],
        stage="collect",
        attempts=4,
        coach_step=1,
    )
    assert result.advance is True
    assert result.stage == "complete"
    assert result.assistant_text == q.expected_answer
    assert result.completion is not None
    assert result.completion.answer == q.expected_answer


def test_two_missing_single_sentence_answer_also_closes_with_the_model():
    """Two missing points must not turn the answer into a plain nudge.

    The live session that exposed the bug had four of six points landed. The
    ladder chose the one-sentence model answer, but only the one-missing case
    was promoted to a completion, so the answer was spoken without a reveal.
    """
    q = question()
    result = evaluate_answer(
        q,
        "Make their make their own food. Using carbon dioxide, water, sunlight.",
        landed=labels()[:4],
        stage="collect",
        attempts=1,
        coach_step=0,
    )
    assert result.advance is True
    assert result.assistant_text == q.expected_answer
    assert result.completion is not None
    assert result.completion.reason == "answer"
    assert result.completion.ask_repeat is False


def test_a_failed_single_sentence_answer_closes_for_practice():
    """>half missing models the answer and asks for a repeat."""
    q = question()
    result = evaluate_answer(
        q,
        "I think it is a process that helps the plant and it is important for life.",
        landed=[],
        stage="collect",
        attempts=0,
        coach_step=0,
    )
    assert result.advance is True
    assert result.assistant_text == q.expected_answer
    assert result.completion is not None
    assert result.completion.reason == "practice"
    assert result.completion.ask_repeat is True


# --- no whole-answer retell ------------------------------------------------


def test_a_full_exact_answer_closes_the_question():
    q = question()
    result = evaluate_answer(
        q,
        q.expected_answer,
        landed=[],
        stage="collect",
        attempts=3,
        coach_step=3,
    )
    assert result.complete is False
    assert result.stage == "followup"
    assert result.landed == labels()
    assert "One more question" in result.assistant_text
    assert "Say the whole answer" not in result.assistant_text


def test_a_later_fragment_returns_to_the_start_not_the_next_point():
    q = question()
    result = evaluate_answer(
        q,
        "Plants use sunlight and water.",
        landed=["plants make their own food", "uses sunlight", "takes in water"],
        stage="collect",
        attempts=3,
        coach_step=3,
    )
    assert result.complete is False
    assert result.advance is False
    # The child skipped the opening, so a point phrase would not make the
    # answer correct. Start the answer again.
    assert result.assistant_text.startswith("Photosynthesis is the process")
    assert "Say the whole answer" not in result.assistant_text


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
    assert result.completion.ask_repeat is True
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


def test_followup_help_closes_in_language_without_readback():
    """A follow-up has no prepared answer, so help closes it in-language.

    Reading back the previous answer would use the wrong target. This is the
    documented exception to "help opens the read-along".
    """
    result = evaluate_answer(
        question(),
        "मुझे नहीं पता",
        landed=[],
        stage="followup",
        attempts=1,
        language="hi",
    )
    assert "thought" not in result.assistant_text.lower()
    assert "ठीक है" in result.assistant_text
    assert result.meta.get("awaiting_echo") is None


# --- silence ---------------------------------------------------------------


def test_silence_offers_the_same_ladder():
    q = question()
    # With no attempt yet, repeat the question; after an attempt, model a
    # complete sentence from the answer.
    first = silence_message(q, landed=[], stage="ask", step=0, attempts=0)
    second = silence_message(q, landed=[], stage="ask", step=1, attempts=1)
    assert first == "What is photosynthesis?"
    assert second == q.expected_answer


# --- copy ------------------------------------------------------------------


def test_spoken_lines_stay_under_the_word_cap_and_free_of_banned_copy():
    q = question()
    lines = [
        decide(q, landed=[], missing=labels(), stage="collect", step=0).text,
        decide(q, landed=["uses sunlight"], missing=labels()[2:], stage="collect", step=0).text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="collect", step=1).text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="collect", step=2).text,
        decide(q, landed=["uses sunlight"], missing=labels()[1:], stage="collect", step=0, repeated="sunlight").text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="retell", step=0).text,
        decide(q, landed=[], missing=labels(), stage="collect", step=3).text,
        too_short_message(q, missing=labels()),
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


def test_pause_nudge_names_only_the_next_missing_part():
    q = question()
    line = remaining_message(q, landed=[labels()[0]], missing=labels()[1:])
    assert line == "sunlight"
    assert line != q.expected_answer
    assert line in q.expected_answer
    assert "You have" not in line
    assert "What about" not in line
    assert "build it" not in line.lower()


# --- authored data ---------------------------------------------------------


def test_every_seeded_point_has_a_spoken_form_and_a_cue():
    for data in QUESTIONS:
        for chunk in data["recall_chunks"]:
            assert chunk.get("spoken"), (data["id"], chunk["label"])
            assert chunk.get("cue"), (data["id"], chunk["label"])
            assert count_words(chunk["cue"]) <= 12, chunk["cue"]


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


def test_a_correction_names_the_point_and_not_its_cue():
    """A correction is one act: the point's words, never the cue too."""
    cases = (
        (next(q for q in HINDI_QUESTIONS if q["id"] == "q-hindi-eidgah-chimta"), "hi"),
        (next(q for q in QUESTIONS if q["id"] == "q-chlorophyll"), "en"),
        (next(q for q in MARATHI_QUESTIONS if q["id"] == "q-marathi-bhitra-fear"), "mr"),
    )
    for data, language in cases:
        q = question(data)
        chunk_labels_ = [chunk["label"] for chunk in data["recall_chunks"]]
        first, *rest = chunk_labels_
        line = decide(
            q,
            landed=rest,
            missing=[first],
            stage="collect",
            step=0,
            language=language,
        ).text
        assert line in q.expected_answer, (data["id"], line)
        assert data["recall_chunks"][0]["cue"] not in line, (data["id"], line)
        assert "?" not in line, (data["id"], line)
def test_a_repeated_answer_gets_the_point_not_the_cue():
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
    chunk = data["recall_chunks"][0]
    assert line == q.expected_answer.split(". ")[0] + "."
    assert chunk["cue"] not in line
    assert "?" not in line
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
def test_followup_closes_in_the_chapter_language_without_praise():
    for language in ("hi", "mr", "hinglish"):
        result = evaluate_answer(
            question(),
            "anything",
            landed=[],
            stage="followup",
            attempts=1,
            language=language,
        )
        expected = copy_for(language)["followup_done"]
        assert result.assistant_text == expected, (language, result.assistant_text)
        assert copy_violations(expected) == []
        lowered = result.assistant_text.lower()
        assert "thought" not in lowered
        assert "great" not in lowered
        assert "good job" not in lowered
        assert "well done" not in lowered
    for language in ("hi", "mr"):
        result = evaluate_answer(
            question(),
            "anything",
            landed=[],
            stage="followup",
            attempts=1,
            language=language,
        )
        import re

        assert not re.search(r"[A-Za-z]{3,}", result.assistant_text)


def test_followup_intro_stays_in_the_chapter_language():
    import re

    cases = (
        (next(q for q in HINDI_QUESTIONS if q["id"] == "q-hindi-eidgah-chimta"), "hi"),
        (next(q for q in MARATHI_QUESTIONS if q["id"] == "q-marathi-bhitra-rain"), "mr"),
    )
    for data, language in cases:
        q = question(data)
        result = evaluate_answer(
            q,
            q.expected_answer,
            landed=[],
            stage="collect",
            attempts=0,
            language=language,
        )
        expected = copy_for(language)["followup_intro"].format(
            follow_up=q.follow_up
        )
        assert expected in result.assistant_text, (language, result.assistant_text)
        assert "One more question" not in result.assistant_text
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


def test_a_correction_is_the_point_and_never_its_cue():
    """Every correction, across every authored question, is one act."""
    for group, language in (
        (QUESTIONS, "en"),
        (QUESTIONS, "hinglish"),
        (HINDI_QUESTIONS, "hi"),
        (MARATHI_QUESTIONS, "mr"),
    ):
        for data in group:
            q = question(data)
            all_labels = [chunk["label"] for chunk in data["recall_chunks"]]
            for chunk in data["recall_chunks"]:
                spoken = chunk.get("spoken") or ""
                cue = chunk.get("cue") or ""
                if not spoken or not cue:
                    continue
                landed = [label for label in all_labels if label != chunk["label"]]
                if not landed:
                    # A one-point question has no landed point to simulate; a
                    # non-empty landed list is all `decide` needs to know the
                    # child has started answering.
                    landed = ["__partial__"]
                name = decide(
                    q,
                    landed=landed,
                    missing=[chunk["label"]],
                    stage="collect",
                    step=0,
                    language=language,
                ).text
                assert name in q.expected_answer, (
                    data["id"],
                    "line is not from the model answer",
                    name,
                )
                assert cue not in name, (data["id"], "name asked the cue", name)
                assert "You have" not in name
                assert "What about" not in name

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
                assert repeated in q.expected_answer, (
                    data["id"],
                    "repeat is not from the answer",
                    repeated,
                )
                assert repeated != q.expected_answer, (
                    data["id"],
                    "repeat read the whole answer",
                    repeated,
                )
                assert cue not in repeated, (data["id"], "repeat asked the cue", repeated)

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
                expected_prompt = prompt_text(q, language)
                assert opening == expected_prompt, (
                    data["id"],
                    "silent opening lost the question",
                    opening,
                )
                assert cue not in opening, (data["id"], "opening asked the cue", opening)
def test_hindi_and_marathi_coaching_lines_are_not_english():
    import re

    cases = (
        (next(q for q in HINDI_QUESTIONS if q["id"] == "q-hindi-eidgah-chimta"), "hi", "मुझे नहीं पता"),
        (next(q for q in MARATHI_QUESTIONS if q["id"] == "q-marathi-bhitra-fear"), "mr", "मला माहीत नाही"),
    )
    for data, language, help_text in cases:
        q = question(data)
        labels_ = [chunk["label"] for chunk in data["recall_chunks"]]
        lines = [
            decide(q, landed=[], missing=labels_, stage="collect", step=0, language=language).text,
            decide(q, landed=[], missing=labels_, stage="collect", step=1, language=language).text,
            decide(q, landed=[], missing=labels_, stage="collect", step=2, language=language).text,
            decide(q, landed=labels_[1:], missing=labels_[:1], stage="collect", step=0, language=language).text,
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
            decide(q, landed=labels_[1:], missing=labels_[:1], stage="collect", step=3, language=language).text,
            decide(q, landed=labels_[1:], missing=labels_[:1], stage="retell", step=0, language=language).text,
            decide(q, landed=labels_[1:], missing=labels_[:1], stage="retell", step=1, language=language).text,
            advance_message(q, missing=labels_[:2], language=language),
            remaining_message(q, landed=labels_[1:], missing=labels_[:1], language=language),
            too_short_message(q, missing=labels_, language=language),
            copy_for(language)["followup_done"],
            copy_for(language)["followup_intro"].format(
                follow_up=data.get("follow_up") or "प्रश्न"
            ),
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


def test_uploaded_chapter_without_a_cue_says_the_point_once():
    """Uploaded chapters have no cue; the correction is the point itself."""
    chunk = {
        "label": "do not produce light",
        "accepts": ["do not produce light"],
        "spoken": "do not produce light",
        "cue": "",
    }
    q = SimpleNamespace(
        id="q-upload",
        prompt="What are non-luminous objects?",
        hint="do not produce light",
        hint_hi=None,
        hint_hinglish=None,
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
        default_cue=q.hint,
    )

    assert decision.text == q.expected_answer
def test_the_hint_is_not_attached_to_a_later_missing_point():
    """The hint describes key point 1; do not append it to key point 2."""
    chunks = [
        {"label": "do not produce light", "accepts": [], "spoken": "do not produce light", "cue": ""},
        {"label": "no light of their own", "accepts": [], "spoken": "no light of their own", "cue": ""},
    ]
    q = SimpleNamespace(
        id="q-upload-2",
        prompt="What are non-luminous objects?",
        hint="do not produce light",
        hint_hi=None,
        hint_hinglish=None,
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
        default_cue=q.hint,
    )
    assert decision.text == q.expected_answer


def test_every_copy_key_is_reachable():
    """A copy key nobody reads is a silently dead asset."""
    from app.tutor.pedagogy.coaching import copy_for

    expected = {
        "greet",
        "model_chunk",
        "needs_practice",
        "complete",
        "stop",
        "try_again",
        "next_question",
        "followup_done",
        "followup_intro",
    }
    for language in ("en", "hi", "mr", "hinglish"):
        assert set(copy_for(language)) == expected


def test_continuation_span_addresses_the_authored_tokens():
    from app.tutor.pedagogy.recast import finish_line

    question = SimpleNamespace(
        expected_answer="Photosynthesis is the process in which green plants make food."
    )
    span = continuation_span(question, "Photosynthesis is the process")

    assert span is not None
    tokens = question.expected_answer.split()
    assert span.text == finish_line(" ".join(tokens[span.start : span.end]), "en")
    assert span.start == 1  # "is the process": three echoed words


def test_continuation_span_uses_the_model_answer_for_uploaded_chapters():
    from app.tutor.pedagogy.question_content import model_answer
    from app.tutor.pedagogy.recast import finish_line

    question = SimpleNamespace(
        expected_answer="",
        recall_chunks=[
            {"label": "a", "spoken": "plants make food"},
            {"label": "b", "spoken": "using sunlight"},
        ],
    )
    span = continuation_span(question, "plants make")

    assert span is not None
    answer = model_answer(question)
    tokens = answer.split()
    assert span.text == finish_line(" ".join(tokens[span.start : span.end]), "en")
    assert "using sunlight" in span.text


def test_pause_parts_splits_on_the_devanagari_danda():
    from app.voice.speech_text import pause_parts

    # Hindi and Marathi lines end in "।"; the splitter must see it as a stop.
    assert pause_parts("हा प्रश्न आहे। उत्तर सांगा.") == [
        "हा प्रश्न आहे।",
        "उत्तर सांगा.",
    ]
