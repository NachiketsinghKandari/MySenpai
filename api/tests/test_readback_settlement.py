"""The shared read-along decision used by both voice transports.

Read-back is practice only: prior landed/missing evidence is returned
unchanged, matched points are reported separately as practiced, and the
question is never complete or newly landed from a read-back.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.tutor.pedagogy.readback import settle_readback


def _question() -> SimpleNamespace:
    return SimpleNamespace(
        id="q1",
        expected_answer="Plants make food using sunlight.",
        recall_chunks=[
            {"label": "plants make food", "spoken": "plants make food"},
            {"label": "using sunlight", "spoken": "using sunlight"},
        ],
    )


def _progress(landed: list[str] | None = None, missing: list[str] | None = None) -> SimpleNamespace:
    if missing is None:
        missing = [
            label for label in ("plants make food", "using sunlight") if label not in (landed or [])
        ]
    return SimpleNamespace(landed_labels=landed or [], missing_labels=missing)


def test_a_verbatim_read_is_practice_not_mastery():
    settlement = settle_readback(
        _question(),
        _progress(),
        "Plants make food using sunlight.",
        "Plants make food using sunlight.",
    )

    assert settlement.landed == []
    assert settlement.missing == ["plants make food", "using sunlight"]
    assert settlement.practiced == ["plants make food", "using sunlight"]
    assert settlement.newly_landed == []
    assert settlement.complete is False


def test_a_partial_read_keeps_prior_evidence_and_reports_practiced():
    settlement = settle_readback(
        _question(),
        _progress(["plants make food"]),
        "using sunlight",
        "Plants make food using sunlight.",
    )

    assert settlement.landed == ["plants make food"]
    assert settlement.missing == ["using sunlight"]
    assert settlement.practiced == ["using sunlight"]
    assert settlement.newly_landed == []
    assert settlement.complete is False


def test_a_wrong_read_changes_nothing_and_is_not_complete():
    settlement = settle_readback(
        _question(),
        _progress(["plants make food"]),
        "I do not remember.",
        "Plants make food using sunlight.",
    )

    assert settlement.landed == ["plants make food"]
    assert settlement.missing == ["using sunlight"]
    assert settlement.practiced == []
    assert settlement.newly_landed == []
    assert settlement.complete is False
