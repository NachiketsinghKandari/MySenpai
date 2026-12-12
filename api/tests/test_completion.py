from __future__ import annotations

from types import SimpleNamespace

from app.tutor.pedagogy.lesson_policy import plan_completion


def question(*, answer: str = "Plants use sunlight and water to make food.", points: int = 4):
    chunks = [
        {"label": f"point {index}", "spoken": f"point {index} words"} for index in range(points)
    ]
    return SimpleNamespace(
        expected_answer=answer,
        recall_chunks=chunks,
    )


def states(*, correct: int, points: int = 4) -> dict[str, str]:
    return {
        f"point {index}": "correct" if index < correct else "missing" for index in range(points)
    }


def test_a_capped_completion_is_practice_regardless_of_share():
    q = question()
    plan = plan_completion(
        q,
        states=states(correct=2),
        missing=["point 2", "point 3"],
    )

    assert plan is not None
    assert plan.reason == "practice"
    assert plan.missing == ("point 2", "point 3")


def test_a_guided_success_is_complete_even_with_points_missing():
    q = question()
    plan = plan_completion(
        q,
        states=states(correct=2),
        missing=["point 2", "point 3"],
        clean=True,
    )

    assert plan is not None
    assert plan.reason == "complete"


def test_an_explicit_missing_list_is_carried_into_the_plan():
    q = question()
    plan = plan_completion(
        q,
        states=states(correct=4),
        missing=["point 0"],
    )

    assert plan is not None
    assert plan.missing == ("point 0",)
    assert plan.reason == "practice"


def test_an_uploaded_question_without_a_written_answer_uses_its_points():
    q = question(answer="", points=2)
    plan = plan_completion(q)

    assert plan is not None
    assert plan.answer == "point 0 words point 1 words"
    assert plan.reason == "practice"
    assert plan.missing == ()


def test_no_answer_and_no_points_has_nothing_to_reveal():
    assert plan_completion(question(answer="", points=0)) is None
