from __future__ import annotations

from types import SimpleNamespace

from app.services import coverage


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


def settings(*, ready: bool = True):
    return SimpleNamespace(
        semantic_grader_enabled=True,
        llm_ready=ready,
        semantic_grader_timeout_s=1.0,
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
