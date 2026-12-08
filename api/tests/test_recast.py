from __future__ import annotations

from types import SimpleNamespace

from app.tutor.pedagogy.coaching import recast_chunk_message
from app.tutor.pedagogy.recast import build_recast, finish_line


def question(*chunks):
    return SimpleNamespace(recall_chunks=list(chunks))


def test_echoes_the_child_then_gives_the_next_words():
    recast = build_recast(
        "small industries are attached to home",
        "small industries are near home",
    )

    assert recast is not None
    assert recast.text == "Small industries are attached to home."
    assert recast.overlap == ["small", "industries", "are"]
    assert recast.correction == ["attached", "to", "home"]
    assert "Almost" not in recast.text
    assert "exactly" not in recast.text.lower()


def test_a_missing_leading_word_models_the_full_point():
    """The first divergence is the missing "small", not just "near"."""
    q = question(
        {
            "label": "small industries are attached to home",
            "spoken": "small industries are attached to home",
        }
    )

    assert build_recast(
        "small industries are attached to home",
        "industries are near home",
    ) is None
    assert (
        recast_chunk_message(
            q,
            "small industries are attached to home",
            "industries are near home",
        )
        == "Small industries are attached to home."
    )


def test_a_short_point_is_not_cut_to_a_postposition_fragment():
    """Hindi "लिए त्याग" is not a sentence; the whole point is."""
    recast = build_recast(
        "अपनों के लिए त्याग",
        "अपनों के लिए",
        language="hi",
    )

    assert recast is not None
    assert recast.text == "अपनों के लिए त्याग।"


def test_a_short_point_is_not_cut_on_a_glue_word():
    recast = build_recast(
        "plants making their own food",
        "plants make meal for themselves",
    )

    assert recast is not None
    # "make" is a grammar variant of "making", so it is not the divergence.
    # The nudge runs through the real content error: "meal" -> "food". The
    # overlap uses the point's wording, so the child hears "making", not their
    # own slip.
    assert recast.text == "Plants making their own food."
    assert recast.overlap == ["plants", "making"]
    assert recast.correction == ["their", "own", "food"]


def test_a_grammar_variant_is_not_the_divergence():
    recast = build_recast(
        "plants making their own food",
        "plants make their own meal",
    )

    assert recast is not None
    assert recast.text == "Plants making their own food."
    assert recast.correction == ["food"]


def test_a_stopped_prefix_echoes_the_last_word_then_carries_the_glue():
    """The echo is the child's word; the nudge keeps the word after it."""
    recast = build_recast(
        "Photosynthesis is the process in which green plants make food",
        "photosynthesis is the process",
    )

    assert recast is not None
    assert recast.text == "Process in which green plants."
    assert recast.overlap == ["process"]


def test_a_stopped_prefix_that_skipped_glue_is_still_a_prefix():
    recast = build_recast(
        "Photosynthesis is the process in which green plants make food",
        "photosynthesis is the process green plants",
    )

    assert recast is not None
    assert recast.text == "Plants make food."
    assert recast.overlap == ["plants"]


def test_a_light_paraphrase_is_nudged_without_the_rest_of_the_answer():
    recast = build_recast(
        "objects that give out light",
        (
            "Luminous objects are objects which glow and produce light. "
            "Examples are candles, bulbs and the sun."
        ),
    )

    assert recast is not None
    assert recast.text == "Objects give out light."
    assert "candles" not in recast.text
    assert "glow" not in recast.text


def test_a_missing_tail_is_given_from_the_shared_word():
    recast = build_recast("releases oxygen", "the plant releases")

    assert recast is not None
    assert recast.text == "Releases oxygen."
    assert recast.overlap == ["releases"]


def test_a_substituted_last_word_keeps_the_subject():
    recast = build_recast(
        "small industries are attached to home",
        "small industries are attached to office",
    )

    assert recast is not None
    assert recast.text == "Industries are attached to home."
    assert recast.overlap == ["industries", "are", "attached", "to"]


def test_a_missing_middle_word_does_not_correct_only_the_tail():
    recast = build_recast(
        "secondary industry takes that product and makes something new",
        "secondary industry takes product and makes new things",
    )

    assert recast is not None
    # The missing word is "something", not the trailing "new".
    assert recast.text == "Makes something new."
    assert recast.correction == ["something", "new"]


def test_a_missing_possessive_stays_with_its_phrase():
    recast = build_recast(
        "plants make their own food using sunlight",
        "plants make food using sunshine",
    )

    assert recast is not None
    assert recast.text == "Plants make their own food using."
    assert recast.correction[:3] == ["their", "own", "food"]


def test_no_clean_anchor_returns_nothing_so_the_caller_can_model_the_point():
    assert build_recast("releases oxygen", "the plant") is None


def test_the_wrapper_falls_back_to_the_full_point():
    q = question({"label": "releases oxygen", "spoken": "releases oxygen"})

    assert (
        recast_chunk_message(q, "releases oxygen", "the plant")
        == "Releases oxygen."
    )


def test_the_wrapper_recasts_the_missed_point_only():
    q = question(
        {
            "label": "small industries are attached to home",
            "spoken": "small industries are attached to home",
        },
        {
            "label": "provide work in villages",
            "spoken": "provide work in villages",
        },
    )

    line = recast_chunk_message(
        q,
        "small industries are attached to home",
        "industries are near home",
    )

    assert line == "Small industries are attached to home."
    assert "provide work in villages" not in line


def test_a_retry_repeats_the_point_without_a_carrier():
    q = question(
        {
            "label": "small industries are attached to home",
            "spoken": "small industries are attached to home",
        }
    )
    label = "small industries are attached to home"

    first = recast_chunk_message(q, label, "industries are near home")
    second = recast_chunk_message(
        q, label, "industries are near home", extend=1
    )

    assert first == "Small industries are attached to home."
    assert second == "small industries are attached to home"


def test_a_wrong_comparison_side_gets_the_side_heading():
    q = question(
        {
            "label": "secondary industry employs many people",
            "spoken": "employs many people",
            "group": "Secondary industry",
        }
    )

    line = recast_chunk_message(
        q,
        "secondary industry employs many people",
        "primary industry employs many people",
    )

    assert line == "Secondary industry: employs many people."


def test_hindi_uses_a_danda():
    recast = build_recast(
        "पौधे अपना भोजन बनाते हैं",
        "पौधे खाना बनाते हैं",
        language="hi",
    )

    assert recast is not None
    assert recast.text.endswith("।")
    assert recast.text.startswith("पौधे")


def test_finish_line_keeps_a_comparison_heading():
    assert (
        finish_line("Secondary industry: employs many people")
        == "Secondary industry: employs many people."
    )
    assert finish_line("releases oxygen", "mr") == "Releases oxygen।"
