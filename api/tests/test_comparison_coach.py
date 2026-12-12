from __future__ import annotations

from types import SimpleNamespace

from app.tutor.pedagogy import comparison as comparison_coach
from app.tutor.pedagogy.comparison import check_comparison_mistake

PRIMARY_1 = "primary industry obtains a product directly from nature"
SECONDARY_1 = "secondary industry takes that product and makes something new"


def comparison_question() -> SimpleNamespace:
    return SimpleNamespace(
        id="q-compare",
        kind="compare",
        prompt="Distinguish between primary and secondary industry.",
        expected_answer=(
            "Primary industry obtains a product directly from nature. "
            "Secondary industry takes that product and makes something new."
        ),
        recall_chunks=[
            {
                "label": PRIMARY_1,
                "accepts": ["obtains a product directly from nature"],
                "group": "Primary industry",
                "side": "left",
                "pair": 1,
            },
            {
                "label": SECONDARY_1,
                "accepts": ["takes that product and makes something new"],
                "group": "Secondary industry",
                "side": "right",
                "pair": 1,
            },
        ],
    )


def settings(*, ready: bool = True, semantic: bool = True) -> SimpleNamespace:
    return SimpleNamespace(
        llm_ready=ready,
        semantic_grader_enabled=semantic,
        semantic_grader_timeout_s=0.9,
        llm_prompt_fragments_enabled=True,
    )


def fake_chat(data: dict | None):
    async def chat_json(system, user, **kwargs):
        return data

    return chat_json


async def test_an_offered_point_is_accepted(monkeypatch):
    monkeypatch.setattr(
        comparison_coach,
        "chat_json",
        fake_chat(
            {
                "action": "correct",
                "point": PRIMARY_1,
                "say": "Careful — that is primary industry, not secondary.",
            }
        ),
    )

    correction = await check_comparison_mistake(
        comparison_question(),
        "Secondary industry gets the product straight from nature.",
        settings=settings(),
    )

    assert correction is not None
    assert correction.action == "correct"
    assert correction.point == PRIMARY_1
    assert correction.say == "Careful — that is primary industry, not secondary."


async def test_a_point_copied_with_its_group_tag_is_still_accepted(monkeypatch):
    monkeypatch.setattr(
        comparison_coach,
        "chat_json",
        fake_chat(
            {
                "action": "correct",
                "point": f"[Primary industry | left] {PRIMARY_1}",
                "say": "Taking it from nature is primary industry, not secondary.",
            }
        ),
    )

    correction = await check_comparison_mistake(
        comparison_question(),
        "Secondary industry obtains a product directly from nature.",
        settings=settings(),
    )

    assert correction is not None
    assert correction.point == PRIMARY_1


async def test_an_invented_point_is_rejected(monkeypatch):
    monkeypatch.setattr(
        comparison_coach,
        "chat_json",
        fake_chat(
            {
                "action": "correct",
                "point": "an invented point",
                "say": "Careful — that is not either industry.",
            }
        ),
    )

    assert (
        await check_comparison_mistake(
            comparison_question(),
            "Secondary industry obtains a product directly from nature.",
            settings=settings(),
        )
        is None
    )


async def test_listen_says_nothing(monkeypatch):
    calls: list[str] = []

    async def chat_json(system, user, **kwargs):
        calls.append(user)
        return {"action": "listen", "say": "Good job!"}

    monkeypatch.setattr(comparison_coach, "chat_json", chat_json)

    assert (
        await check_comparison_mistake(
            comparison_question(),
            "Primary industry obtains a product directly from nature.",
            settings=settings(),
        )
        is None
    )
    assert len(calls) == 1


async def test_no_llm_means_no_check(monkeypatch):
    async def fail(*args, **kwargs):
        raise AssertionError("the model must not be called when the LLM is off")

    monkeypatch.setattr(comparison_coach, "chat_json", fail)

    assert (
        await check_comparison_mistake(
            comparison_question(),
            "Secondary industry obtains a product directly from nature.",
            settings=settings(ready=False),
        )
        is None
    )
    assert (
        await check_comparison_mistake(
            comparison_question(),
            "Secondary industry obtains a product directly from nature.",
            settings=settings(semantic=False),
        )
        is None
    )


async def test_an_answer_giveaway_is_rejected(monkeypatch):
    q = comparison_question()
    q.expected_answer = "Primary industry gets raw materials from nature."
    q.recall_chunks = [
        {
            "label": "obtains raw materials from nature",
            "accepts": [],
            "group": "Primary industry",
            "side": "left",
            "pair": 1,
        },
        {
            "label": "makes goods in a factory",
            "accepts": [],
            "group": "Secondary industry",
            "side": "right",
            "pair": 1,
        },
    ]
    monkeypatch.setattr(
        comparison_coach,
        "chat_json",
        fake_chat(
            {
                "action": "correct",
                "point": "obtains raw materials from nature",
                "say": "Primary industry gets raw materials from nature.",
            }
        ),
    )

    assert (
        await check_comparison_mistake(
            q,
            "Secondary industry gets raw materials from nature.",
            settings=settings(),
        )
        is None
    )


async def test_a_follow_up_question_is_not_spoken(monkeypatch):
    monkeypatch.setattr(
        comparison_coach,
        "chat_json",
        fake_chat(
            {
                "action": "correct",
                "point": PRIMARY_1,
                "say": "Is primary industry the one that gets it from nature?",
            }
        ),
    )

    assert (
        await check_comparison_mistake(
            comparison_question(),
            "Secondary industry obtains a product directly from nature.",
            settings=settings(),
        )
        is None
    )


async def test_a_duplicated_correction_line_is_rejected(monkeypatch):
    line = "Taking it from nature is primary industry, not secondary."
    monkeypatch.setattr(
        comparison_coach,
        "chat_json",
        fake_chat(
            {
                "action": "correct",
                "point": PRIMARY_1,
                "say": f"{line}\n{line}",
            }
        ),
    )

    assert (
        await check_comparison_mistake(
            comparison_question(),
            "Secondary industry obtains a product directly from nature.",
            settings=settings(),
        )
        is None
    )


async def test_a_long_correction_is_trimmed_to_fourteen_words(monkeypatch):
    long_line = " ".join(f"word{number}" for number in range(1, 21))
    monkeypatch.setattr(
        comparison_coach,
        "chat_json",
        fake_chat(
            {
                "action": "correct",
                "point": PRIMARY_1,
                "say": long_line,
            }
        ),
    )

    correction = await check_comparison_mistake(
        comparison_question(),
        "Secondary industry obtains a product directly from nature.",
        settings=settings(),
    )

    assert correction is not None
    assert len(correction.say.split()) == comparison_coach.MAX_SAY_WORDS == 14


async def test_the_comparison_prompt_uses_the_sessions_language_question(monkeypatch):
    captured: dict[str, str] = {}

    async def chat_json(system, user, **kwargs):
        captured["user"] = user
        return {"action": "listen"}

    monkeypatch.setattr(comparison_coach, "chat_json", chat_json)
    question = comparison_question()
    question.prompt_hi = "प्राथमिक और द्वितीयक उद्योग में अंतर बताइए।"

    await check_comparison_mistake(
        question,
        "Primary industry obtains a product directly from nature.",
        language="hi",
        settings=settings(),
    )

    assert "प्राथमिक और द्वितीयक उद्योग में अंतर बताइए।" in captured["user"]
    assert (
        "Comparison question: Distinguish between primary and secondary industry."
        not in captured["user"]
    )
