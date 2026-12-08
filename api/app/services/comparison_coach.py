"""Compatibility shim for `app.tutor.pedagogy.comparison`."""

from app.tutor.pedagogy.comparison import (
    MAX_SAY_WORDS,
    ComparisonCorrection,
    check_comparison_mistake,
)

__all__ = ["MAX_SAY_WORDS", "ComparisonCorrection", "check_comparison_mistake"]
