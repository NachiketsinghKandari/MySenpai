"""Shared assistance constant for the recitation loop.

One budget for every kind of help on a question: pause continuations,
graded corrections, silence/idle nudges and hints all spend from it.
"""

from __future__ import annotations

# Shared cap on assistance actions per question. Reset only on a new question.
ASSISTANCE_BUDGET = 3

__all__ = ["ASSISTANCE_BUDGET"]
