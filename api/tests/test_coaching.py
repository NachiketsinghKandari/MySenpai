from __future__ import annotations

from types import SimpleNamespace

from app.seed import HINDI_QUESTIONS, MARATHI_QUESTIONS, QUESTIONS
from app.services.coaching import (
    BANNED_PHRASES,
    MAX_LINE_WORDS,
    advance_message,
    copy_for,
    copy_violations,
    decide,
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
from app.services.dialogue import evaluate_answer, silence_message
from app.services.text import count_words, natural_list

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


# --- signals ---------------------------------------------------------------


def test_a_cued_nudge_asks_the_question_without_naming_the_answer():
    q = question()
    landed = ["plants make their own food", "uses sunlight", "takes in carbon dioxide"]
    decision = decide(
        q,
        landed=landed,
        missing=[label for label in labels() if label not in landed],
        stage="collect",
        step=0,
    )
    # The cue is the ask. It must not also name the missing answer ("Water?")
    # in the same breath: that gives the answer and asks for it at once.
    assert decision.text == "What comes up from the roots?"
    assert "Water" not in decision.text
    assert "You have" not in decision.text
    assert decision.step == 1
    assert not decision.awaiting_echo


def test_nothing_landed_uses_the_cue_form_without_a_you_have_clause():
    q = question()
    decision = decide(q, landed=[], missing=labels(), stage="collect", step=0)
    assert decision.text == "What do plants make for themselves?"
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
    assert second.text.startswith("What about")
    assert third.step == 3
    assert third.text.startswith("What about")
    assert fourth.step == 4
    assert fourth.text.startswith("What about")
    assert fifth.step == 5
    assert fifth.awaiting_echo is True
    assert fifth.advance is False
    assert "plants making their own food" in fifth.text
    assert "?" not in fifth.text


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
    assert model.awaiting_echo is True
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


def test_explicit_help_goes_straight_to_the_model_and_readback():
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
    assert result.meta["coach_step"] == nudge_budget(labels()) + 1
    assert result.meta["awaiting_echo"] is True
    assert result.assistant_text.startswith("Say it with me")


def test_capped_ladder_stays_and_repeats_instead_of_moving_on():
    q = question()
    decision = decide(
        q, landed=[], missing=labels(), stage="collect", step=nudge_budget(labels())
    )
    assert decision.advance is False
    assert decision.awaiting_echo is True
    assert decision.text.startswith("Say it with me")
    assert "plants making their own food" in decision.text
    assert "?" not in decision.text


def test_explicit_help_during_echo_opens_the_full_readback():
    """Saying "I don't know" while repeating must not skip the question."""
    q = question()
    result = evaluate_answer(
        q,
        "I don't know",
        landed=[],
        stage="collect",
        attempts=1,
        awaiting_echo=True,
    )
    assert result.assistant_text.startswith("Say it with me")
    assert result.meta["awaiting_echo"] is True
    assert result.meta["coach_reason"] == "explicit_help"
    assert result.advance is False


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
    # It answers gently with the next point instead of starting the ladder.
    assert result.stage == "collect"
    assert result.assistant_text == "What about plants making their own food?"


def test_a_landed_point_resets_the_ladder():
    q = question()
    # The child was two rungs deep, then added a new idea.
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
    # The reset asks the next cue, without naming the missing answer.
    assert result.assistant_text == "What do plants make for themselves?"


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
    assert repeat.assistant_text.startswith("You said that twice")
    assert "chlorophyll" not in repeat.assistant_text.lower()
    assert repeat.meta["coach_step"] == 1

    again = evaluate_answer(
        q,
        sentence,
        landed=repeat.landed,
        stage="collect",
        attempts=2,
        coach_step=repeat.meta["coach_step"],
        previous_text=sentence,
    )
    assert again.assistant_text.startswith("What about")


# --- echo ------------------------------------------------------------------


def test_echo_that_covers_the_answer_completes_the_question():
    q = question()
    result = evaluate_answer(
        q,
        q.expected_answer,
        landed=labels(),
        stage="collect",
        attempts=3,
        coach_step=3,
        awaiting_echo=True,
    )
    assert result.complete is True
    assert result.advance is True


def test_echo_with_a_gap_advances_and_records_what_is_missing():
    q = question()
    result = evaluate_answer(
        q,
        "Plants use sunlight and water.",
        landed=["plants make their own food", "uses sunlight", "takes in water"],
        stage="collect",
        attempts=3,
        coach_step=3,
        awaiting_echo=True,
    )
    assert result.complete is False
    assert result.advance is True
    assert "carbon dioxide" in result.assistant_text
    assert "Say it with me:" in result.assistant_text


# --- retell ----------------------------------------------------------------


def test_retell_has_to_contain_the_points_on_its_own():
    q = question()
    result = evaluate_answer(
        q,
        "It happens in the leaf.",
        landed=labels(),
        stage="retell",
        attempts=2,
        coach_step=0,
    )
    assert result.stage == "retell"
    assert result.complete is False
    assert result.advance is False
    assert "Say the whole answer" in result.assistant_text


def test_second_stalled_retell_closes_the_question():
    q = question()
    result = evaluate_answer(
        q,
        "It happens in the leaf.",
        landed=labels(),
        stage="retell",
        attempts=3,
        coach_step=1,
    )
    assert result.complete is True
    assert result.advance is True


def test_explicit_help_at_retell_models_the_answer_and_opens_readback():
    """"I don't know" at the retell must not ask for the retell again."""
    q = question()
    result = evaluate_answer(
        q,
        "I can't remember.",
        landed=labels(),
        stage="retell",
        attempts=2,
        coach_step=0,
    )
    assert result.stage == "retell"
    assert result.complete is False
    assert result.advance is False
    assert result.meta["coach_reason"] == "explicit_help"
    assert result.meta["coach_step"] == 2
    assert result.meta["awaiting_echo"] is True
    if result.missing:
        assert result.assistant_text.startswith("Say it with me")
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
    assert result.meta["awaiting_echo"] is True
    assert result.assistant_text.startswith("Say it with me")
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
    first = silence_message(q, landed=[], stage="ask", step=0)
    second = silence_message(q, landed=[], stage="ask", step=1)
    assert first == "What do plants make for themselves?"
    assert second.startswith("What about")


# --- copy ------------------------------------------------------------------


def test_spoken_lines_stay_under_the_word_cap_and_free_of_banned_copy():
    q = question()
    lines = [
        decide(q, landed=[], missing=labels(), stage="collect", step=0).text,
        decide(q, landed=["uses sunlight"], missing=labels()[2:], stage="collect", step=0).text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="collect", step=1).text,
        decide(q, landed=labels()[:2], missing=labels()[2:], stage="collect", step=2).text,
        decide(q, landed=["uses sunlight"], missing=labels()[1:], stage="collect", step=0, repeated="sunlight").text,
        decide(q, landed=labels(), missing=["takes in water"], stage="retell", step=0).text,
        decide(q, landed=labels(), missing=["takes in water"], stage="retell", step=1).text,
        decide(q, landed=[], missing=labels(), stage="collect", step=3).text,
        too_short_message(q, missing=labels()),
        advance_message(q, missing=labels()[2:]),
    ]
    for line in lines:
        assert line, "a spoken line must not be empty"
        assert count_words(line) <= MAX_LINE_WORDS, line
        assert copy_violations(line) == [], line

    model = decide(
        q,
        landed=labels()[:2],
        missing=labels()[2:],
        stage="collect",
        step=nudge_budget(labels()[2:]),
    ).text
    assert q.expected_answer not in model
    assert "?" not in model


def test_banned_phrases_cover_the_old_silence_copy():
    assert "no rush" in BANNED_PHRASES
    assert copy_violations("No rush. You've got this.") == ["no rush", "you've got this"]
    assert "build it together" in copy_violations("Let's build it together.")


def test_pause_nudge_names_only_the_next_missing_part():
    q = question()
    line = remaining_message(q, landed=[labels()[0]], missing=labels()[1:])
    assert line.startswith("You have")
    assert "What about" in line
    assert "build it" not in line.lower()
    assert count_words(line) <= MAX_LINE_WORDS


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


def test_a_cued_nudge_never_names_the_answer_term_and_asks_its_question():
    """The chimta/chlorophyll bug: "Chimta? What did he buy?" is two asks."""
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
        chunk = data["recall_chunks"][0]
        assert chunk["cue"] in line, (data["id"], line)
        assert chunk["spoken"] not in line, (data["id"], line)


def test_a_repeated_answer_word_is_not_named_before_the_question():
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
    assert "chlorophyll" not in line.lower()
    assert "What colour is it inside the leaf?" in line


def test_explicit_help_speaks_in_the_chapter_language():
    for language, marker in (("hi", "मेरे साथ कहो"), ("mr", "माझ्यासोबत म्हणा")):
        result = evaluate_answer(
            question(),
            "I don't know",
            landed=[],
            stage="collect",
            attempts=0,
            language=language,
        )
        assert marker in result.assistant_text, (language, result.assistant_text)
        assert "Say it with me" not in result.assistant_text
        assert result.meta["awaiting_echo"] is True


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


def test_no_seeded_question_names_the_missing_term_and_asks_its_cue():
    """One act per line, across every authored question in all languages."""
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
                ask = decide(
                    q,
                    landed=landed,
                    missing=[chunk["label"]],
                    stage="collect",
                    step=0,
                    language=language,
                ).text
                name = decide(
                    q,
                    landed=landed,
                    missing=[chunk["label"]],
                    stage="collect",
                    step=1,
                    language=language,
                ).text
                assert cue in ask, (data["id"], "ask lost the cue", ask)
                assert spoken not in ask, (data["id"], "ask named the answer", ask)
                assert spoken in name, (data["id"], "name lost the point", name)
                assert cue not in name, (data["id"], "name asked the cue", name)
                model = decide(
                    q,
                    landed=landed,
                    missing=[chunk["label"]],
                    stage="collect",
                    step=nudge_budget([chunk["label"]]),
                    language=language,
                ).text
                assert "?" not in model, (data["id"], "model asked a question", model)
                assert cue not in model, (data["id"], "model re-asked the cue", model)
                assert " ".join(spoken.split()[:6]) in model, (
                    data["id"],
                    "model lost the answer",
                    model,
                )
                repeated = decide(
                    q,
                    landed=landed,
                    missing=[chunk["label"]],
                    stage="collect",
                    step=0,
                    language=language,
                    repeated=spoken,
                ).text
                assert spoken not in repeated, (
                    data["id"],
                    "repeat named the answer",
                    repeated,
                )
                assert cue in repeated, (data["id"], "repeat lost the cue", repeated)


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


def test_uploaded_chapter_without_a_cue_does_not_repeat_the_term():
    """Uploaded chapters have no cue and hint == key_points[0]; do not stutter."""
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
    line = decision.text.lower()

    assert line.count("do not produce light") == 1
    assert line == "you have non-luminous objects. what about do not produce light?"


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
    assert decision.text.lower().count("do not produce light") == 1
    assert decision.text == (
        "You have do not produce light. What about no light of their own?"
    )
