from __future__ import annotations


def test_indic_matras_and_viramas_survive_normalization():
    from app.tutor.text_utils import normalize

    assert normalize("कुत्र्याचे नाव") == "कुत्र्याचे नाव"
    assert normalize("हामिद और दादी अमीना") == "हामिद और दादी अमीना"
    # A danda is punctuation, not part of the word.
    assert normalize("गोष्ट संपली।") == "गोष्ट संपली"


def test_a_partial_marathi_answer_does_not_match_the_full_label():
    from app.tutor.pedagogy.grading import phrase_present

    label = "कुत्र्याचे नाव भुलू"
    assert not phrase_present("गोष्टीतील कुत्र्याचे नाव", label)
    assert phrase_present("गोष्टीतील कुत्र्याचे नाव भुलू होते", label)


def test_small_grammar_variants_are_the_same_word():
    from app.tutor.text_utils import same_word

    assert same_word("make", "making")
    assert same_word("make", "makes")
    assert same_word("use", "using")
    assert same_word("use", "uses")
    assert same_word("industry", "industries")
    assert same_word("attach", "attached")
    assert same_word("own", "owns")
    assert same_word("gas", "gases")
    assert same_word("class", "classes")
    assert same_word("leaf", "leaves")
    assert same_word("was", "were")
    assert same_word("has", "have")
    assert same_word("made", "make")
    assert same_word("used", "use")
    assert same_word("goes", "go")
    assert same_word("died", "die")
    assert same_word("run", "running")


def test_a_different_content_word_is_not_a_grammar_variant():
    from app.tutor.text_utils import same_word

    assert not same_word("near", "attached")
    assert not same_word("glow", "give")
    assert not same_word("produce", "give")
    assert not same_word("primary", "secondary")
    assert not same_word("obtains", "gets")
    assert not same_word("sunlight", "sun")
    assert not same_word("food", "soil")
    assert not same_word("water", "vapour")
    assert not same_word("life", "lives")
    assert not same_word("make", "meal")
    # Suffix stripping must not turn a noun into a verb or a different noun.
    assert not same_word("flower", "flow")
    assert not same_word("number", "numb")
    assert not same_word("liver", "live")
