"""Shared seed helpers.

Kept out of ``seed.py`` so the demo content bank can build chunks without
importing the chapter bank, and so each file stays inside the size ratchet.
"""

from __future__ import annotations


def chunks(*items: tuple) -> list[dict]:
    """Build recall chunks.

    Each item is `(label, accepts)`, optionally
    `(label, accepts, spoken, implied_by)`. `spoken` is the short noun
    phrase used in Senpai's sentences ("water"), and `implied_by` lists points
    that already cover it ("gas exchange" is covered by both gas directions).
    """
    chunks: list[dict] = []
    for item in items:
        chunk: dict = {"label": item[0], "accepts": item[1]}
        if len(item) > 2 and item[2]:
            chunk["spoken"] = item[2]
        if len(item) > 3 and item[3]:
            chunk["implied_by"] = list(item[3])
        chunks.append(chunk)
    return chunks
