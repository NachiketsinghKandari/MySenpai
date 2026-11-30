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
