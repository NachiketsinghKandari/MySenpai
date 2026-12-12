"""The uploaded material is the oracle.

These tests exercise the parser directly: no vision or chat call is made, so
the suite stays hermetic while pinning the rules that keep a teacher's wording
from being reworded, corrected, or invented.
"""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.content import ingestion as materials, source_split
from app.content.ingestion import (
    ExtractedQuestion,
    parse_extraction,
    question_rows,
    split_source,
)
from app.database import SessionLocal
from app.database_models import Chapter, Question
from app.platform.llm_client import LLMError
from app.routers.materials import _question_out
from app.tutor.pedagogy.slot_correction import merge_required_words

SOURCE = (
    "Q1. What is photosynthesis?\n"
    "Photosynthesis is the process by which green plants make food using sunlight, "
    "carbon dioxide and water."
)
ANSWER = (
    "Photosynthesis is the process by which green plants make food using sunlight, "
    "carbon dioxide and water."
)


def test_a_rewritten_answer_is_flagged_and_replaced_by_the_source_quote():
    data = {
        "questions": [
            {
                "question": "What is photosynthesis?",
                "answer": "Plants make food from sunlight.",
                "source_question": "What is photosynthesis?",
                "source_answer": ANSWER,
                "key_points": ["green plants", "sunlight", "carbon dioxide", "water"],
            }
        ]
    }

    result = parse_extraction(data, source=SOURCE)

    assert len(result.questions) == 1
    question = result.questions[0]
    assert question.answer == ANSWER
    assert question.needs_review is True


@pytest.mark.parametrize("invented", ["", "What is bhakti?"])
def test_an_answer_only_item_is_dropped_not_surfaced(invented):
    source = "Bhakti means loving devotion to God."
    data = {
        "questions": [
            {
                "question": invented,
                "answer": "Bhakti means loving devotion to God.",
                "source_question": "",
                "source_answer": "Bhakti means loving devotion to God.",
                "key_points": ["Bhakti", "loving devotion", "God"],
            }
        ]
    }

    assert parse_extraction(data, source=source).questions == []


def test_answer_only_sections_do_not_add_questions():
    source = (
        "Q1. What is photosynthesis?\n"
        f"{ANSWER}\n"
        "मौखिक\n"
        "1. भक्ति का अर्थ ईश्वर के प्रति प्रेम है।\n"
        "लिखित\n"
        "1. भक्ति का अर्थ ईश्वर के प्रति प्रेम है।\n"
    )
    printed = {
        "question": "What is photosynthesis?",
        "answer": ANSWER,
        "source_question": "What is photosynthesis?",
        "source_answer": ANSWER,
        "key_points": ["green plants", "sunlight"],
    }
    answer_only = {
        "question": "",
        "answer": "भक्ति का अर्थ ईश्वर के प्रति प्रेम है।",
        "source_question": "",
        "source_answer": "भक्ति का अर्थ ईश्वर के प्रति प्रेम है।",
    }

    result = parse_extraction({"questions": [printed, answer_only]}, source=source)

    assert len(result.questions) == 1
    assert result.questions[0].question == "What is photosynthesis?"


@pytest.mark.parametrize("label", ["उत्तर:", "उत्तर -", "Ans.", "Answer:"])
def test_answer_labels_are_stripped_and_every_word_is_kept(label):
    source = "प्रश्न 1. भक्ति किसे कहते हैं?\nउत्तर: भक्ति का अर्थ ईश्वर के प्रति प्रेम है।"
    correct = "भक्ति का अर्थ ईश्वर के प्रति प्रेम है।"
    data = {
        "questions": [
            {
                "question": "भक्ति किसे कहते हैं?",
                "answer": f"{label} {correct}",
                "source_question": "भक्ति किसे कहते हैं?",
                "source_answer": f"{label} {correct}",
                "key_points": ["भक्ति", "ईश्वर", "प्रेम"],
            }
        ]
    }

    question = parse_extraction(data, source=source).questions[0]

    assert question.answer == correct
    assert question.source_answer == correct
    assert question.needs_review is False


def test_hindi_matra_is_preserved_and_a_fabricated_spelling_never_wins():
    source = "प्रश्न 1. भक्ति किसे कहते हैं?\nउत्तर: भक्ति का अर्थ ईश्वर के प्रति प्रेम है।"
    correct = "भक्ति का अर्थ ईश्वर के प्रति प्रेम है।"
    data = {
        "questions": [
            {
                "question": "भक्ति किसे कहते हैं?",
                "answer": "भक्त्र का अर्थ ईश्वर के प्रति प्रेम है।",
                "source_question": "भक्ति किसे कहते हैं?",
                "source_answer": correct,
                "key_points": ["भक्ति", "ईश्वर", "प्रेम"],
            }
        ]
    }

    question = parse_extraction(data, source=source).questions[0]

    assert question.answer == correct
    assert "भक्ति" in question.answer
    assert "भक्त्र" not in question.answer
    assert question.needs_review is True


def test_a_fabricated_source_span_is_flagged_not_presented_as_quoted():
    source = "प्रश्न 1. भक्ति किसे कहते हैं?\nउत्तर: भक्ति का अर्थ ईश्वर के प्रति प्रेम है।"
    correct = "भक्ति का अर्थ ईश्वर के प्रति प्रेम है।"
    data = {
        "questions": [
            {
                "question": "भक्ति किसे कहते हैं?",
                "answer": correct,
                "source_question": "भक्ति किसे कहते हैं?",
                "source_answer": "भक्त्र का अर्थ ईश्वर के प्रति प्रेम है।",
                "key_points": ["भक्ति", "ईश्वर", "प्रेम"],
            }
        ]
    }

    question = parse_extraction(data, source=source).questions[0]

    assert question.answer == correct
    assert "भक्त्र" not in question.source_answer
    assert question.needs_review is True


def test_a_model_that_flags_everything_does_not_override_exact_quotes():
    data = {
        "questions": [
            {
                "question": "What is photosynthesis?",
                "answer": ANSWER,
                "source_question": "What is photosynthesis?",
                "source_answer": ANSWER,
                "key_points": ["green plants", "sunlight"],
                "needs_review": True,
            }
        ]
    }

    question = parse_extraction(data, source=SOURCE).questions[0]

    assert question.needs_review is False


def test_without_a_source_the_models_review_flag_is_kept():
    data = {
        "questions": [
            {
                "question": "What is photosynthesis?",
                "answer": ANSWER,
                "source_question": "What is photosynthesis?",
                "source_answer": ANSWER,
                "needs_review": True,
            }
        ]
    }

    question = parse_extraction(data).questions[0]

    assert question.needs_review is True


def test_unclear_in_a_question_or_answer_is_flagged():
    source = "Q1. What is [unclear]?\n[unclear] is the process by which plants make food."
    data = {
        "questions": [
            {
                "question": "What is [unclear]?",
                "answer": "[unclear] is the process by which plants make food.",
                "source_question": "What is [unclear]?",
                "source_answer": "[unclear] is the process by which plants make food.",
                "key_points": ["plants", "food"],
            }
        ]
    }

    question = parse_extraction(data, source=source).questions[0]

    assert question.needs_review is True


def test_two_identical_prompts_merge_into_one_question():
    data = {
        "questions": [
            {
                "question": "What is photosynthesis?",
                "answer": ANSWER,
                "source_question": "What is photosynthesis?",
                "source_answer": ANSWER,
                "key_points": ["green plants", "food"],
            },
            {
                "question": "Q1. What is photosynthesis?",
                "answer": ANSWER,
                "source_question": "What is photosynthesis?",
                "source_answer": ANSWER,
                "key_points": ["sunlight", "food"],
            },
        ]
    }

    result = parse_extraction(data, source=SOURCE)

    assert len(result.questions) == 1
    assert result.questions[0].key_points == ["green plants", "food", "sunlight"]


def test_duplicate_prompts_merge_required_words():
    item = {
        "question": "What is photosynthesis?",
        "answer": ANSWER,
        "source_question": "What is photosynthesis?",
        "source_answer": ANSWER,
        "key_points": ["green plants", "sunlight"],
    }
    data = {
        "questions": [
            {**item, "required_words": ["green plants", "sunlight"]},
            {**item, "required_words": ["sunlight", "carbon dioxide"]},
        ]
    }

    result = parse_extraction(data, source=SOURCE)

    assert len(result.questions) == 1
    assert result.questions[0].required_words == [
        "green plants",
        "sunlight",
        "carbon dioxide",
    ]


TABLE_SOURCE = (
    "Q2. Distinguish between Co-operative Society and Joint Stock Company.\n"
    "Basis | Co-operative Society | Joint Stock Company\n"
    "Formation | Formed by at least 10 persons | Formed by at least 2 persons\n"
    "Liability | Limited liability of members | Limited liability of shareholders\n"
)


def _comparison_row(basis: str, left: str, right: str) -> dict:
    answer = (
        f"Co-operative Society: {left}. "
        f"Joint Stock Company: {right}."
    )
    question = (
        f"Distinguish between Co-operative Society and Joint Stock Company: {basis}"
    )
    return {
        "question": question,
        "answer": answer,
        "source_question": question,
        "source_answer": answer,
        "key_points": [left, right],
        "comparison": {
            "left": {"label": "Co-operative Society", "points": [left]},
            "right": {"label": "Joint Stock Company", "points": [right]},
        },
    }


def test_a_two_row_table_becomes_two_comparison_questions_not_four():
    data = {
        "questions": [
            _comparison_row(
                "Formation",
                "Formed by at least 10 persons",
                "Formed by at least 2 persons",
            ),
            _comparison_row(
                "Liability",
                "Limited liability of members",
                "Limited liability of shareholders",
            ),
        ]
    }

    result = parse_extraction(data, source=TABLE_SOURCE)

    assert len(result.questions) == 2
    assert all(question.comparison is not None for question in result.questions)
    first = result.questions[0]
    assert first.comparison is not None
    assert first.comparison.left.points == ["Formed by at least 10 persons"]
    assert first.comparison.right.points == ["Formed by at least 2 persons"]
    assert first.key_points == [
        "Formed by at least 10 persons",
        "Formed by at least 2 persons",
    ]
    assert "Co-operative Society:" in first.answer
    assert "Joint Stock Company:" in first.answer
    assert first.needs_review is False


def test_a_table_row_answer_names_both_printed_sides():
    source = (
        "Q3. Distinguish between primary industry and secondary industry.\n"
        "Basis | Primary industry | Secondary industry\n"
        "Nature | obtains a product directly from nature | processes primary products\n"
    )
    answer = (
        "Primary industry: obtains a product directly from nature. "
        "Secondary industry: processes primary products."
    )
    question = "Distinguish between primary industry and secondary industry: Nature"
    data = {
        "questions": [
            {
                "question": question,
                "answer": answer,
                "source_question": question,
                "source_answer": answer,
                "key_points": [
                    "obtains a product directly from nature",
                    "processes primary products",
                ],
                "comparison": {
                    "left": {
                        "label": "Primary industry",
                        "points": ["obtains a product directly from nature"],
                    },
                    "right": {
                        "label": "Secondary industry",
                        "points": ["processes primary products"],
                    },
                },
            }
        ]
    }

    question_out = parse_extraction(data, source=source).questions[0]

    assert question_out.answer.startswith("Primary industry:")
    assert "Secondary industry:" in question_out.answer
    assert question_out.needs_review is False


def test_unclear_in_a_comparison_is_flagged():
    source = (
        "Q4. Distinguish between primary industry and secondary industry.\n"
        "Basis | Primary industry | Secondary industry\n"
        "Nature | obtains a product directly from [unclear] | processes primary products\n"
    )
    answer = (
        "Primary industry: obtains a product directly from [unclear]. "
        "Secondary industry: processes primary products."
    )
    question = "Distinguish between primary industry and secondary industry: Nature"
    data = {
        "questions": [
            {
                "question": question,
                "answer": answer,
                "source_question": question,
                "source_answer": answer,
                "comparison": {
                    "left": {
                        "label": "Primary industry",
                        "points": ["obtains a product directly from [unclear]"],
                    },
                    "right": {
                        "label": "Secondary industry",
                        "points": ["processes primary products"],
                    },
                },
            }
        ]
    }

    question_out = parse_extraction(data, source=source).questions[0]

    assert question_out.needs_review is True


def test_duplicate_prompts_merge_two_halves_of_one_answer():
    source = "Q1. Distinguish between A and B?\nA is one. B is two."
    data = {
        "questions": [
            {
                "question": "Distinguish between A and B?",
                "answer": "A is one.",
                "source_question": "Distinguish between A and B?",
                "source_answer": "A is one.",
                "key_points": ["A is one"],
            },
            {
                "question": "Distinguish between A and B?",
                "answer": "B is two.",
                "source_question": "Distinguish between A and B?",
                "source_answer": "B is two.",
                "key_points": ["B is two"],
            },
        ]
    }

    result = parse_extraction(data, source=source)

    assert len(result.questions) == 1
    question = result.questions[0]
    assert question.answer == "A is one. B is two."
    assert question.source_answer == "A is one. B is two."
    assert question.needs_review is True


def test_question_rows_build_paired_compare_chunks_with_side_aware_labels():
    data = {
        "questions": [
            _comparison_row(
                "Formation",
                "Formed by at least 10 persons",
                "Formed by at least 2 persons",
            ),
            _comparison_row(
                "Liability",
                "Limited liability of members",
                "Limited liability of shareholders",
            ),
        ]
    }
    result = parse_extraction(data, source=TABLE_SOURCE)

    rows = question_rows(result)

    assert len(rows) == 2
    assert [row["kind"] for row in rows] == ["compare", "compare"]
    first = rows[0]
    chunks = first["recall_chunks"]
    assert [chunk["side"] for chunk in chunks] == ["left", "right"]
    assert [chunk["group"] for chunk in chunks] == [
        "Co-operative Society",
        "Joint Stock Company",
    ]
    assert [chunk["pair"] for chunk in chunks] == [1, 1]
    assert chunks[0]["label"] == (
        "Co-operative Society: Formed by at least 10 persons"
    )
    assert chunks[0]["spoken"] == "Formed by at least 10 persons"
    assert chunks[0]["accepts"] == [
        "Formed by at least 10 persons",
        "Co-operative Society Formed by at least 10 persons",
    ]
    assert first["key_points"] == [
        "Formed by at least 10 persons",
        "Formed by at least 2 persons",
    ]
    assert "Formation" in first["prompt"]
    assert "Liability" in rows[1]["prompt"]


@pytest.mark.parametrize(
    "comparison",
    [
        None,
        {},
        {"left": {"label": "A", "points": ["one"]}},
        {"left": {"label": "A", "points": []}, "right": {"label": "B", "points": ["two"]}},
        {"left": {"label": "A", "points": ["one"]}, "right": {"label": "B", "points": "two"}},
        {"left": "A", "right": "B"},
        "not a comparison",
    ],
)
def test_parse_extraction_ignores_malformed_comparisons(comparison):
    source = "Q1. What is x?\nx is y."
    data = {
        "questions": [
            {
                "question": "What is x?",
                "answer": "x is y.",
                "source_question": "What is x?",
                "source_answer": "x is y.",
                "comparison": comparison,
            }
        ]
    }

    result = parse_extraction(data, source=source)

    assert len(result.questions) == 1
    assert result.questions[0].comparison is None


def test_an_unsupported_comparison_falls_back_to_recall():
    data = {
        "questions": [
            {
                "question": "What is photosynthesis?",
                "answer": ANSWER,
                "source_question": "What is photosynthesis?",
                "source_answer": ANSWER,
                "key_points": ["green plants", "sunlight", "carbon dioxide"],
                "required_words": ["carbon dioxide"],
                "comparison": {
                    "left": {
                        "label": "Plants",
                        "points": ["make food using sunlight"],
                    },
                    "right": {
                        "label": "Invented side",
                        "points": ["quantum flux"],
                    },
                },
            }
        ]
    }

    result = parse_extraction(data, source=SOURCE)

    assert len(result.questions) == 1
    question = result.questions[0]
    assert question.comparison is None
    assert question.needs_review is True
    rows = question_rows(result)
    assert rows[0]["kind"] == "recall"
    assert "carbon dioxide" in rows[0]["required_words"]
    assert "sunlight" in rows[0]["required_words"]


def test_split_source_keeps_page_blocks_intact():
    page_one = ("--- Page 1 ---\n" + "alpha " * 10).strip()
    page_two = ("--- Page 2 ---\n" + "beta " * 10).strip()

    chunks = split_source(f"{page_one}\n\n{page_two}", limit=80, overlap=0)

    assert len(chunks) == 2
    assert chunks[0] == page_one
    assert chunks[1] == page_two


def test_split_source_hard_splits_an_oversized_page():
    paragraphs = [
        f"Paragraph {index}: " + "word " * 20 for index in range(4)
    ]
    page = "--- Page 1 ---\n" + "\n\n".join(paragraphs)

    chunks = split_source(page, limit=120, overlap=0)

    assert len(chunks) > 1
    assert all(len(chunk) <= 120 for chunk in chunks)
    assert sum("--- Page 1 ---" in chunk for chunk in chunks) == 1


def test_extract_overlap_chars_is_800():
    assert source_split.EXTRACT_OVERLAP_CHARS == 800
    assert materials.EXTRACT_OVERLAP_CHARS == 800


def test_split_source_overlap_starts_on_a_word_boundary():
    text = " ".join(f"word{index}" for index in range(100))
    whole_words = set(text.split())

    chunks = split_source(text, limit=200, overlap=50)

    assert len(chunks) == len(split_source(text, limit=200, overlap=0))
    head = chunks[1].split("\n\n", 1)[0]
    assert head.split()
    assert all(word in whole_words for word in head.split())


def test_split_source_overlap_drops_the_previous_page_marker():
    page_one = ("--- Page 1 ---\n" + "alpha " * 10).strip()
    page_two = ("--- Page 2 ---\n" + "beta " * 10).strip()

    chunks = split_source(f"{page_one}\n\n{page_two}", limit=80, overlap=800)

    assert len(chunks) == 2
    assert chunks[0] == page_one
    head = chunks[1].split("\n\n", 1)[0]
    assert head.startswith("alpha")
    assert "--- Page 1 ---" not in chunks[1]
    assert chunks[1].count("--- Page 2 ---") == 1


ALPHA_ANSWER = "alpha is the first letter of the Greek alphabet."
BETA_ANSWER = "beta is the second letter of the Greek alphabet."
ALPHA_ITEM = {
    "question": "What is alpha?",
    "answer": ALPHA_ANSWER,
    "source_question": "What is alpha?",
    "source_answer": ALPHA_ANSWER,
    "key_points": ["first letter", "Greek alphabet"],
}
BETA_ITEM = {
    "question": "What is beta?",
    "answer": BETA_ANSWER,
    "source_question": "What is beta?",
    "source_answer": BETA_ANSWER,
    "key_points": ["second letter", "Greek alphabet"],
}


def _page(number: int, question: str, answer: str) -> str:
    return f"--- Page {number} ---\n{question}\n{answer}"


def _alpha_page(number: int) -> str:
    return _page(number, "Q1. What is alpha?", ALPHA_ANSWER)


def _beta_page(number: int) -> str:
    return _page(number, "Q2. What is beta?", BETA_ANSWER)


async def test_a_large_source_is_split_across_calls_and_merged(monkeypatch):
    source = f"{_alpha_page(1)}\n\n{_beta_page(2)}"
    calls: list[tuple[str, int]] = []

    async def fake_chat_json(system, user, *, max_tokens=0, **kwargs):
        calls.append((user, max_tokens))
        if "beta" in user:
            return {"title": "", "questions": [BETA_ITEM]}
        return {"title": "Greek letters", "questions": [ALPHA_ITEM]}

    monkeypatch.setattr(source_split, "EXTRACT_CHUNK_CHARS", 100)
    monkeypatch.setattr(materials, "chat_json", fake_chat_json)

    result = await materials.extract_questions(source, fallback_title="Uploaded chapter")

    assert len(calls) == 2
    assert all(max_tokens == 8000 for _, max_tokens in calls)
    assert [question.question for question in result.questions] == [
        "What is alpha?",
        "What is beta?",
    ]
    assert result.title == "Greek letters"
    assert result.source_chars == len(source)


async def test_duplicate_prompts_across_chunks_merge(monkeypatch):
    source = f"{_alpha_page(1)}\nfirst page\n\n{_alpha_page(2)}\nsecond page"
    first = {**ALPHA_ITEM, "key_points": ["first letter"]}
    second = {**ALPHA_ITEM, "key_points": ["Greek alphabet"]}

    async def fake_chat_json(system, user, *, max_tokens=0, **kwargs):
        if "second page" in user:
            return {"questions": [second]}
        return {"questions": [first]}

    monkeypatch.setattr(source_split, "EXTRACT_CHUNK_CHARS", 110)
    monkeypatch.setattr(materials, "chat_json", fake_chat_json)

    result = await materials.extract_questions(source)

    assert len(result.questions) == 1
    assert result.questions[0].key_points == ["first letter", "Greek alphabet"]


async def test_a_prompt_carried_by_overlap_dedupes_to_one_question(monkeypatch):
    source = f"{_alpha_page(1)}\n\n{_beta_page(2)}"
    calls: list[str] = []

    async def fake_chat_json(system, user, *, max_tokens=0, **kwargs):
        calls.append(user)
        if "What is alpha?" in user:
            return {"questions": [ALPHA_ITEM]}
        return {"questions": [BETA_ITEM]}

    monkeypatch.setattr(source_split, "EXTRACT_CHUNK_CHARS", 100)
    monkeypatch.setattr(materials, "chat_json", fake_chat_json)

    result = await materials.extract_questions(source)

    # The second chunk reaches alpha only through its overlap head, so both
    # calls return the alpha item and the merge keeps exactly one question.
    assert len(calls) == 2
    assert [question.question for question in result.questions] == ["What is alpha?"]


async def test_an_overlong_source_is_truncated_with_a_warning(monkeypatch, caplog):
    # Exactly 45,000 chars once extract_questions strips the text.
    source = "word " * 8999 + "words"
    assert len(source) == 45_000
    item = {
        "question": "word",
        "answer": "word word word word word",
        "source_question": "word",
        "source_answer": "word word word word word",
        "key_points": ["word"],
    }
    chunks_seen: list[str] = []

    async def fake_chat_json(system, user, *, max_tokens=0, **kwargs):
        chunks_seen.append(user.removeprefix("Material:\n\n"))
        return {"questions": [item]}

    # Overlap off so the chunk total measures the truncated text alone.
    monkeypatch.setattr(source_split, "EXTRACT_OVERLAP_CHARS", 0)
    monkeypatch.setattr(materials, "chat_json", fake_chat_json)

    with caplog.at_level(logging.WARNING, logger="app.content.ingestion"):
        result = await materials.extract_questions(source)

    assert "Source truncated to 40000 chars (dropped 5000 of 45000)" in caplog.text
    assert sum(len(chunk) for chunk in chunks_seen) <= 40_000
    assert result.source_chars == 40_000
    assert len(result.questions) == 1


async def test_one_failed_chunk_logs_the_failure_summary(monkeypatch, caplog):
    source = f"{_alpha_page(1)}\n\n{_beta_page(2)}"

    async def fake_chat_json(system, user, *, max_tokens=0, **kwargs):
        if "beta" in user:
            raise LLMError("chunk timed out")
        return {"questions": [ALPHA_ITEM]}

    monkeypatch.setattr(source_split, "EXTRACT_CHUNK_CHARS", 100)
    monkeypatch.setattr(materials, "chat_json", fake_chat_json)

    with caplog.at_level(logging.WARNING, logger="app.content.ingestion"):
        result = await materials.extract_questions(source)

    assert [question.question for question in result.questions] == ["What is alpha?"]
    assert "Extraction completed with 1 failed chunk(s) out of 2" in caplog.text


async def test_one_failed_chunk_does_not_drop_the_others(monkeypatch):
    source = f"{_alpha_page(1)}\n\n{_beta_page(2)}"

    async def fake_chat_json(system, user, *, max_tokens=0, **kwargs):
        if "beta" in user:
            raise LLMError("chunk timed out")
        return {"questions": [ALPHA_ITEM]}

    monkeypatch.setattr(source_split, "EXTRACT_CHUNK_CHARS", 100)
    monkeypatch.setattr(materials, "chat_json", fake_chat_json)

    result = await materials.extract_questions(source)

    assert [question.question for question in result.questions] == ["What is alpha?"]


async def test_every_chunk_failing_raises(monkeypatch):
    async def fake_chat_json(system, user, *, max_tokens=0, **kwargs):
        raise LLMError("provider down")

    monkeypatch.setattr(materials, "chat_json", fake_chat_json)

    with pytest.raises(LLMError):
        await materials.extract_questions(_alpha_page(1))


def test_title_falls_back_to_the_caller_value():
    result = parse_extraction({"questions": []}, fallback_title="My chapter")

    assert result.title == "My chapter"
    assert result.questions == []


def test_question_rows_populate_required_words_for_recall_and_sanitize_llm_phrases():
    data = {
        "questions": [
            {
                "question": "What is photosynthesis?",
                "answer": ANSWER,
                "source_question": "What is photosynthesis?",
                "source_answer": ANSWER,
                "key_points": ["green plants", "sunlight", "carbon dioxide", "water"],
                "required_words": ["carbon dioxide", "quantum flux", "the process", "sunlight"],
            }
        ]
    }

    result = parse_extraction(data, source=SOURCE)
    rows = question_rows(result)

    assert result.questions[0].required_words == [
        "carbon dioxide",
        "quantum flux",
        "the process",
        "sunlight",
    ]
    assert rows[0]["kind"] == "recall"
    assert all("hint" not in row for row in rows)
    bag = rows[0]["required_words"]
    assert "carbon dioxide" in bag
    assert "sunlight" in bag
    assert "green plants" in bag
    assert "quantum flux" not in bag
    assert "the process" not in bag


def test_question_rows_leave_required_words_none_for_comparisons():
    data = {
        "questions": [
            _comparison_row(
                "Formation",
                "Formed by at least 10 persons",
                "Formed by at least 2 persons",
            )
        ]
    }

    rows = question_rows(parse_extraction(data, source=TABLE_SOURCE))

    assert rows[0]["kind"] == "compare"
    assert all("hint" not in row for row in rows)
    assert rows[0]["required_words"] is None


def test_a_non_list_required_words_is_ignored_not_fatal():
    data = {
        "questions": [
            {
                "question": "What is photosynthesis?",
                "answer": ANSWER,
                "source_question": "What is photosynthesis?",
                "source_answer": ANSWER,
                "key_points": ["sunlight", "carbon dioxide"],
                "required_words": "carbon dioxide",
            }
        ]
    }

    result = parse_extraction(data, source=SOURCE)
    rows = question_rows(result)

    assert result.questions[0].required_words == []
    assert "carbon dioxide" in rows[0]["required_words"]


def _login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": "meera@mysenpai.app", "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_required_words_survive_extract_out_to_imported_question(client: TestClient):
    item = ExtractedQuestion(
        question="What is photosynthesis?",
        answer=ANSWER,
        key_points=["green plants", "sunlight", "carbon dioxide", "water"],
        required_words=["carbon dioxide"],
        source_question="What is photosynthesis?",
        source_answer=ANSWER,
    )
    extracted = _question_out(item)

    assert extracted.required_words == ["carbon dioxide"]
    assert "needs_question" not in extracted.model_dump()

    response = client.post(
        "/api/materials/import",
        headers=_login(client),
        json={
            "title": "Photosynthesis notes",
            "subject_id": "sub-science-7",
            "questions": [extracted.model_dump()],
        },
    )

    assert response.status_code == 200, response.text
    chapter_id = response.json()["chapter_id"]
    with SessionLocal() as db:
        stored = db.scalars(
            select(Question).where(Question.chapter_id == chapter_id)
        ).all()
    assert len(stored) == 1
    assert "carbon dioxide" in (stored[0].required_words or [])


@pytest.mark.parametrize(
    "comparison",
    [
        {
            "left": {"label": "", "points": ["stays the same"]},
            "right": {"label": "Variable", "points": ["changes"]},
        },
        {
            "left": {"label": "Control", "points": ["stays the same"]},
            "right": {"label": "Variable", "points": []},
        },
    ],
)
def test_import_rejects_an_incomplete_comparison(client: TestClient, comparison):
    response = client.post(
        "/api/materials/import",
        headers=_login(client),
        json={
            "title": "Control notes",
            "subject_id": "sub-science-7",
            "questions": [
                {
                    "question": "Distinguish between a control and a variable.",
                    "answer": "Control: stays the same. Variable: changes.",
                    "key_points": ["stays the same", "changes"],
                    "comparison": comparison,
                }
            ],
        },
    )

    assert response.status_code == 400, response.text
    assert "Question 1" in response.json()["detail"]


def _import_questions(client: TestClient, questions: list[dict]):
    return client.post(
        "/api/materials/import",
        headers=_login(client),
        json={
            "title": "Control notes",
            "subject_id": "sub-science-7",
            "questions": questions,
        },
    )


def _import_with_subject(client: TestClient, subject_id: str, questions: list[dict]):
    return client.post(
        "/api/materials/import",
        headers=_login(client),
        json={
            "title": "Control notes",
            "subject_id": subject_id,
            "questions": questions,
        },
    )


_ENGLISH_QUESTION = {
    "question": "What is photosynthesis?",
    "answer": ANSWER,
    "key_points": ["green plants", "sunlight"],
}
_HINDI_QUESTION = {
    "question": "भक्ति किसे कहते हैं?",
    "answer": "भक्ति का अर्थ ईश्वर के प्रति प्रेम है।",
    "key_points": ["ईश्वर के प्रति प्रेम"],
}
_MARATHI_QUESTION = {
    "question": "भुलूला कशाची भीती वाटत होती?",
    "answer": "भुलूला मोठ्या आवाजाची भीती वाटत होती।",
    "key_points": ["मोठ्या आवाजाची भीती"],
}


@pytest.mark.parametrize(
    "subject_id,question,expected_language,expect_warning",
    [
        ("sub-science-7", _ENGLISH_QUESTION, "en", False),
        ("sub-hindi-7", _HINDI_QUESTION, "hi", False),
        ("sub-marathi-7", _HINDI_QUESTION, "hi", True),
        ("sub-hindi-7", _ENGLISH_QUESTION, "en", True),
        ("sub-science-7", _MARATHI_QUESTION, "mr", False),
    ],
)
def test_import_reports_detected_language_and_subject_mismatch(
    client: TestClient, subject_id, question, expected_language, expect_warning
):
    response = _import_with_subject(client, subject_id, [question])

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["language"] == expected_language
    assert bool(body["warning"]) is expect_warning
    if expect_warning:
        assert "subject is" in body["warning"]
    with SessionLocal() as db:
        assert db.get(Chapter, body["chapter_id"]).language == expected_language


def test_import_without_key_points_is_rejected(client: TestClient):
    response = _import_questions(
        client,
        [
            {
                "question": "What is a control?",
                "answer": "The part that does not change.",
                "key_points": [" ", ""],
            }
        ],
    )

    assert response.status_code == 400, response.text
    assert "Question 1" in response.json()["detail"]


def test_import_with_a_repeated_key_point_is_rejected(client: TestClient):
    response = _import_questions(
        client,
        [
            {
                "question": "What is a control?",
                "answer": "The part that does not change and stays the same.",
                "key_points": ["stays the same", "Stays The Same"],
            }
        ],
    )

    assert response.status_code == 400, response.text
    assert "Question 1" in response.json()["detail"]


def test_import_with_a_repeated_comparison_point_is_rejected(client: TestClient):
    response = _import_questions(
        client,
        [
            {
                "question": "Distinguish between a control and a variable.",
                "answer": "Control: stays the same. Variable: changes.",
                "key_points": ["stays the same", "changes"],
                "comparison": {
                    "left": {
                        "label": "Control",
                        "points": ["stays the same", "Stays The Same"],
                    },
                    "right": {"label": "Variable", "points": ["changes"]},
                },
            }
        ],
    )

    assert response.status_code == 400, response.text
    assert "Question 1" in response.json()["detail"]


def test_an_imported_question_carries_no_variants_traps_or_follow_up(
    client: TestClient,
):
    key_points = ["green plants", "sunlight", "carbon dioxide", "water"]
    response = _import_questions(
        client,
        [
            {
                "question": "What is photosynthesis?",
                "answer": ANSWER,
                "key_points": [*key_points, " "],
                "required_words": ["carbon dioxide"],
            }
        ],
    )

    assert response.status_code == 200, response.text
    chapter_id = response.json()["chapter_id"]
    with SessionLocal() as db:
        stored = db.scalars(
            select(Question).where(Question.chapter_id == chapter_id)
        ).all()
        language = db.get(Chapter, chapter_id).language
    question = stored[0]
    assert question.traps == []
    assert question.follow_up is None
    assert question.prompt_hi is None
    assert question.prompt_hinglish is None
    assert question.prompt_mr is None
    assert question.required_words == merge_required_words(
        ANSWER, key_points, ["carbon dioxide"], language
    )
