from __future__ import annotations

from types import SimpleNamespace

from app.tutor.pedagogy import coverage


def light_question():
    return SimpleNamespace(
        id="q-light",
        prompt="What are luminous objects?",
        expected_answer=(
            "Luminous objects give out light, for example candles, bulbs and the sun."
        ),
        recall_chunks=[
            {"label": "objects that give out light", "accepts": []},
            {"label": "examples are candles, bulbs and the sun", "accepts": []},
        ],
    )


def comparison_question():
    return SimpleNamespace(
        id="q-compare",
        kind="compare",
        prompt="Distinguish between primary and secondary industry.",
        expected_answer="Primary industry obtains a product directly from nature.",
        recall_chunks=[
            {
                "label": "obtains a product directly from nature",
                "accepts": ["gets it from nature"],
                "group": "Primary industry",
                "side": "left",
                "pair": 1,
            },
            {
                "label": "takes that product and makes something new",
                "accepts": [],
                "group": "Secondary industry",
                "side": "right",
                "pair": 1,
            },
        ],
    )


def settings(*, ready: bool = True):
    return SimpleNamespace(
        semantic_grader_enabled=True,
        llm_ready=ready,
        semantic_grader_timeout_s=1.0,
        llm_prompt_fragments_enabled=True,
    )


def test_parse_keeps_only_known_labels_in_question_order():
    labels = ["objects that give out light", "examples are candles, bulbs and the sun"]
    parsed = coverage._parse(
        {
            "covered": [
                "examples are candles, bulbs and the sun",
                "an invented point",
                "objects that give out light",
            ]
        },
        labels,
    )
    assert parsed == labels


async def test_check_maps_different_words_onto_the_existing_point(monkeypatch):
    async def fake_chat_json(system, user, **kwargs):
        assert "glow and produce light" in user
        assert "Key points:" in user
        return {"covered": ["objects that give out light"]}

    monkeypatch.setattr(coverage, "chat_json", fake_chat_json)
    monkeypatch.setattr(coverage, "get_settings", lambda: settings())

    hits = await coverage.check_coverage(
        light_question(),
        "Luminous objects are objects which glow and produce light.",
    )
    assert hits == ["objects that give out light"]


async def test_check_is_off_without_an_llm(monkeypatch):
    monkeypatch.setattr(coverage, "get_settings", lambda: settings(ready=False))
    result = await coverage.check_coverage(
        light_question(),
        "Luminous objects are objects which glow and produce light.",
    )
    assert result is None


async def test_check_ignores_a_one_word_answer(monkeypatch):
    async def fail(*args, **kwargs):
        raise AssertionError("the model should not be called for one word")

    monkeypatch.setattr(coverage, "chat_json", fail)
    monkeypatch.setattr(coverage, "get_settings", lambda: settings())
    assert await coverage.check_coverage(light_question(), "Luminous.") is None


def test_points_block_shows_the_comparison_group():
    q = comparison_question()
    labels = [chunk["label"] for chunk in q.recall_chunks]

    block = coverage._points_block(q, labels)

    assert "1. [Primary industry] obtains a product directly from nature" in block
    assert (
        "2. [Secondary industry] takes that product and makes something new"
        in block
    )
    assert "also accepted: gets it from nature" in block


async def test_comparison_prompt_allows_either_side_first(monkeypatch):
    captured: dict[str, str] = {}

    async def fake_chat_json(system, user, **kwargs):
        captured["system"] = system
        captured["user"] = user
        return {"covered": []}

    monkeypatch.setattr(coverage, "chat_json", fake_chat_json)
    monkeypatch.setattr(coverage, "get_settings", lambda: settings())

    await coverage.check_coverage(
        comparison_question(),
        "Secondary industry takes that product and makes something new.",
    )

    assert "[Primary industry]" in captured["user"]
    assert "[Secondary industry]" in captured["user"]
    assert (
        "the child may take either side first and may interleave points"
        in captured["system"]
    )
    assert "Never require the other side first." in captured["system"]


async def test_the_coverage_prompt_uses_the_sessions_language_question(monkeypatch):
    captured: dict[str, str] = {}

    async def fake_chat_json(system, user, **kwargs):
        captured["user"] = user
        return {"covered": []}

    monkeypatch.setattr(coverage, "chat_json", fake_chat_json)
    monkeypatch.setattr(coverage, "get_settings", lambda: settings())

    question = light_question()
    question.prompt_hi = "चमकीली वस्तुएँ क्या हैं?"
    await coverage.check_coverage(
        question,
        "Luminous objects are objects which glow and produce light.",
        language="hi",
    )

    assert "चमकीली वस्तुएँ क्या हैं?" in captured["user"]
    assert "Question: What are luminous objects?" not in captured["user"]
