from __future__ import annotations

from types import SimpleNamespace

from app.tutor.pedagogy.lesson_policy import correction_load, plan_completion


def question(*, answer: str = "Plants use sunlight and water to make food.", points: int = 4):
    chunks = [
        {"label": f"point {index}", "spoken": f"point {index} words"}
        for index in range(points)
    ]
    return SimpleNamespace(
        expected_answer=answer,
        recall_chunks=chunks,
    )


def test_a_clean_answer_gets_the_full_answer_without_a_repeat():
    q = question()
    plan = plan_completion(q, states={}, correction_tries={})

    assert plan is not None
    assert plan.answer == q.expected_answer
    assert plan.ask_repeat is False
    assert plan.reason == "clean"


def test_more_than_half_the_points_corrected_asks_for_one_repeat():
    q = question(points=4)
    tries = {"point 0": 1, "point 1": 1, "point 2": 1}
    plan = plan_completion(q, states={}, correction_tries=tries)

    assert plan is not None
    assert plan.ask_repeat is True
    assert plan.reason == "shaky"


def test_exactly_half_is_not_shaky():
    q = question(points=4)
    tries = {"point 0": 1, "point 1": 1}
    plan = plan_completion(q, states={}, correction_tries=tries)

    assert plan is not None
    assert plan.ask_repeat is False
    assert plan.reason == "clean"


def test_a_wrong_point_counts_even_without_a_try():
    q = question(points=3)
    plan = plan_completion(
        q,
        states={"point 0": "wrong", "point 1": "wrong", "point 2": "correct"},
        correction_tries={},
    )

    assert plan is not None
    assert plan.ask_repeat is True
    assert correction_load(
        ["point 0", "point 1", "point 2"],
        states={"point 0": "wrong", "point 1": "wrong", "point 2": "correct"},
    ) > 0.5


def test_a_long_ladder_counts_as_shaky_even_when_points_are_eventually_correct():
    q = question(points=6)
    plan = plan_completion(q, states={}, correction_tries={}, attempts=4)

    assert plan is not None
    assert plan.ask_repeat is True
    assert plan.reason == "shaky"


def test_a_capped_question_always_asks_for_the_repeat():
    q = question()
    plan = plan_completion(
        q,
        states={"point 0": "wrong"},
        correction_tries={},
        missing=["point 0"],
        force_repeat=True,
    )

    assert plan is not None
    assert plan.ask_repeat is True
    assert plan.reason == "practice"
    assert plan.missing == ("point 0",)


def test_an_uploaded_question_without_a_written_answer_uses_its_points():
    q = question(answer="", points=2)
    plan = plan_completion(q)

    assert plan is not None
    assert plan.answer == "point 0 words point 1 words"


def test_no_answer_and_no_points_has_nothing_to_reveal():
    assert plan_completion(question(answer="", points=0)) is None
