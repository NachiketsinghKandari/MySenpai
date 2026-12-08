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


def states(*, correct: int, points: int = 4) -> dict[str, str]:
    return {
        f"point {index}": "correct" if index < correct else "missing"
        for index in range(points)
    }


def test_a_clean_answer_moves_on_without_a_repeat():
    q = question()
    plan = plan_completion(q, states=states(correct=4), correction_tries={})

    assert plan is not None
    assert plan.answer == q.expected_answer
    assert plan.ask_repeat is False
    assert plan.reason == "clean"


def test_a_small_gap_gets_the_answer_without_a_repeat():
    q = question()
    plan = plan_completion(q, states=states(correct=3), correction_tries={})

    assert plan is not None
    assert plan.ask_repeat is False
    assert plan.reason == "answer"
    assert plan.missing == ("point 3",)


def test_exactly_half_missing_does_not_ask_for_a_repeat():
    q = question()
    plan = plan_completion(q, states=states(correct=2), correction_tries={})

    assert plan is not None
    assert plan.ask_repeat is False
    assert plan.reason == "answer"


def test_more_than_half_missing_asks_for_one_repeat():
    q = question()
    plan = plan_completion(q, states=states(correct=1), correction_tries={})

    assert plan is not None
    assert plan.ask_repeat is True
    assert plan.reason == "practice"


def test_nothing_landed_asks_for_one_repeat():
    q = question(points=3)
    plan = plan_completion(q, states=states(correct=0, points=3), correction_tries={})

    assert plan is not None
    assert plan.ask_repeat is True
    assert plan.reason == "practice"
    assert plan.missing == ("point 0", "point 1", "point 2")


def test_a_corrected_point_gets_the_answer_without_a_repeat():
    q = question()
    plan = plan_completion(
        q,
        states=states(correct=4),
        correction_tries={"point 0": 1},
    )

    assert plan is not None
    assert plan.ask_repeat is False
    assert plan.reason == "answer"


def test_an_explicit_missing_list_wins_over_the_state_map():
    q = question()
    plan = plan_completion(
        q,
        states=states(correct=4),
        correction_tries={},
        missing=["point 0"],
    )

    assert plan is not None
    assert plan.missing == ("point 0",)
    assert plan.reason == "answer"
    assert plan.ask_repeat is False


def test_a_capped_question_with_a_small_gap_does_not_ask_for_a_repeat():
    q = question()
    plan = plan_completion(
        q,
        states=states(correct=3),
        correction_tries={},
        missing=["point 3"],
    )

    assert plan is not None
    assert plan.ask_repeat is False
    assert plan.reason == "answer"
    assert plan.missing == ("point 3",)


def test_an_uploaded_question_without_a_written_answer_uses_its_points():
    q = question(answer="", points=2)
    plan = plan_completion(q)

    assert plan is not None
    assert plan.answer == "point 0 words point 1 words"


def test_no_answer_and_no_points_has_nothing_to_reveal():
    assert plan_completion(question(answer="", points=0)) is None


def test_correction_load_still_reports_how_much_needed_correction():
    labels = ["point 0", "point 1", "point 2"]
    assert (
        correction_load(
            labels,
            states={
                "point 0": "wrong",
                "point 1": "wrong",
                "point 2": "correct",
            },
        )
        > 0.5
    )
