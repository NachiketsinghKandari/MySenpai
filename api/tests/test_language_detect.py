"""Scored chapter-language detection, pinned against the seed corpus."""

from __future__ import annotations

import pytest

from app.content.language_detect import detect_language, script_of
from app.seed import HINDI_QUESTIONS, MARATHI_QUESTIONS, QUESTIONS


def test_seed_chapters_detect_from_their_joined_text():
    english = " ".join(
        f"{q['prompt']} {q['expected_answer']}" for q in QUESTIONS
    )
    hindi = " ".join(
        f"{q['prompt_hi']} {q['expected_answer']}" for q in HINDI_QUESTIONS
    )
    marathi = " ".join(
        f"{q['prompt_mr']} {q['expected_answer']}" for q in MARATHI_QUESTIONS
    )

    assert detect_language(english) == "en"
    assert detect_language(hindi) == "hi"
    assert detect_language(marathi) == "mr"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("भुलूला मोठ्या आवाजाची भीती वाटत होती।", "mr"),
        ("पावसाळी रात्री भुलूने काय केले?", "mr"),
        ("हामिद ने मेले से क्या खरीदा और क्यों?", "hi"),
        # 19 Devanagari codepoints: passes the 8-char gate here even though
        # script_of (20 chars) still calls it latin.
        ("भक्ति का अर्थ प्रेम है।", "hi"),
        # Pinned accepted false negative: no scoring token at all, so the
        # 0-0 tie defaults to hi.
        ("मुलगा घरी गेला।", "hi"),
        # Pinned short-line edge: the Devanagari in the quoted tail clears
        # both the 8-char gate and the latin count, so the tie goes to hi.
        ("What is भक्ति का अर्थ?", "hi"),
    ],
)
def test_indic_lines_score_to_their_language(text, expected):
    assert detect_language(text) == expected


def test_joined_seed_hinglish_prompts_detect_as_hinglish():
    prompts = [
        q["prompt_hinglish"]
        for q in [*QUESTIONS, *HINDI_QUESTIONS]
        if q.get("prompt_hinglish")
    ]

    assert len(prompts) >= 4
    assert detect_language(" ".join(prompts)) == "hinglish"


@pytest.mark.parametrize(
    "question_id,expected",
    [
        ("q-photosynthesis", "hinglish"),
        ("q-chlorophyll", "hinglish"),
        ("q-stomata", "hinglish"),
        ("q-leaves-factory", "hinglish"),
        # Pinned false negative: only two distinct Roman markers (kaise,
        # hain), below the three-marker rule, so it stays English.
        ("q-insectivorous", "en"),
        # Same pinned shape: kya and hai are only two distinct markers.
        ("q-symbiosis", "en"),
        ("q-hindi-eidgah-characters", "hinglish"),
        ("q-hindi-eidgah-chimta", "hinglish"),
        ("q-hindi-eidgah-friends", "hinglish"),
        ("q-hindi-eidgah-lesson", "hinglish"),
    ],
)
def test_seed_hinglish_prompts_individually(question_id, expected):
    by_id = {q["id"]: q for q in [*QUESTIONS, *HINDI_QUESTIONS]}
    assert detect_language(by_id[question_id]["prompt_hinglish"]) == expected


def test_english_science_answer_paragraph_is_english():
    assert detect_language(QUESTIONS[0]["expected_answer"]) == "en"


def test_english_page_quoting_one_devanagari_word_stays_english():
    text = (
        "Photosynthesis is the process in which green plants use sunlight, "
        "carbon dioxide and water to make glucose. The Hindi word प्रकाश "
        "simply means light in this paragraph about leaves and food."
    )

    assert detect_language(text) == "en"


def test_english_page_with_a_small_quoted_clause_stays_english():
    text = (
        "The teacher explained the word for devotion, then went on to describe "
        "how green plants use sunlight, carbon dioxide and water to make their "
        "own food in their leaves, quoting 'भक्ति का अर्थ प्रेम है' as a short "
        "example before returning to the diagram of the chloroplast."
    )

    assert detect_language(text) == "en"


@pytest.mark.parametrize("text", ["", "   ", "12345"])
def test_empty_and_number_only_samples_are_english(text):
    assert detect_language(text) == "en"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("", "empty"),
        ("   ", "empty"),
        # 19 Devanagari codepoints: under script_of's 20-char bar.
        ("भक्ति का अर्थ प्रेम है।", "latin"),
        (HINDI_QUESTIONS[0]["prompt_hi"], "devanagari"),
    ],
)
def test_script_of_pins(text, expected):
    assert script_of(text) == expected
