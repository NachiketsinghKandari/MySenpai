from __future__ import annotations

from app.services.text import trailing_repeat_count


def test_counts_a_repeated_closing_phrase():
    said = (
        "photosynthesis is the process of "
        "photosynthesis is the process of "
        "photosynthesis is the process of"
    )
    assert trailing_repeat_count(said) >= 3


def test_a_normal_sentence_counts_once():
    assert trailing_repeat_count("the plant makes its own food using sunlight") == 1


def test_short_speech_counts_once():
    assert trailing_repeat_count("it makes food") == 1


def test_devanagari_repeats_are_counted():
    said = "प्रकाश संश्लेषण वह प्रक्रिया है " * 3
    assert trailing_repeat_count(said) >= 2


def test_indic_matras_and_viramas_survive_normalization():
    from app.services.text import normalize

    assert normalize("कुत्र्याचे नाव") == "कुत्र्याचे नाव"
    assert normalize("हामिद और दादी अमीना") == "हामिद और दादी अमीना"
    # A danda is punctuation, not part of the word.
    assert normalize("गोष्ट संपली।") == "गोष्ट संपली"


def test_a_partial_marathi_answer_does_not_match_the_full_label():
    from app.services.dialogue import phrase_present

    label = "कुत्र्याचे नाव भुलू"
    assert not phrase_present("गोष्टीतील कुत्र्याचे नाव", label)
    assert phrase_present("गोष्टीतील कुत्र्याचे नाव भुलू होते", label)
