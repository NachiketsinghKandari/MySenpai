"""The shared read-along decision used by both voice transports."""

from __future__ import annotations

from types import SimpleNamespace

from app.tutor.pedagogy.readback import settle_readback


def _question() -> SimpleNamespace:
    return SimpleNamespace(
        id="q1",
        expected_answer="Plants make food.",
        recall_chunks=[
            {"label": "plants make food", "spoken": "plants make food"},
            {"label": "using sunlight", "spoken": "using sunlight"},
        ],
    )


def _progress(landed: list[str] | None = None) -> SimpleNamespace:
    return SimpleNamespace(landed_labels=landed or [])


def test_an_exact_repeat_covers_every_point():
    settlement = settle_readback(
        _question(), _progress(), "Plants make food.", "Plants make food."
    )

    assert settlement.landed == ["plants make food", "using sunlight"]
    assert settlement.missing == []
    assert settlement.newly_landed == ["plants make food", "using sunlight"]
    assert settlement.complete is True


def test_a_partial_read_keeps_earlier_points_and_reports_the_gap():
    settlement = settle_readback(
        _question(),
        _progress(["plants make food"]),
        "using sunlight",
        "Plants make food using sunlight.",
    )

    assert settlement.landed == ["plants make food", "using sunlight"]
    assert settlement.missing == []
    assert settlement.newly_landed == ["using sunlight"]
    assert settlement.complete is True


def test_a_wrong_read_changes_nothing_and_is_not_complete():
    settlement = settle_readback(
        _question(),
        _progress(["plants make food"]),
        "I do not remember.",
        "Plants make food using sunlight.",
    )

    assert settlement.landed == ["plants make food"]
    assert settlement.missing == ["using sunlight"]
    assert settlement.newly_landed == []
    assert settlement.complete is False
