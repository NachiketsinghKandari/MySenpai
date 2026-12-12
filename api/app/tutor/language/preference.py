"""The student's app-language preference.

It changes the interface copy (buttons and navigation labels), never which
chapters Home shows or the language a recitation is voiced in. ``None`` keeps
legacy accounts on English copy until they choose.
"""

from __future__ import annotations

PRIMARY_LANGUAGES = ("en", "hinglish", "hi", "mr")

__all__ = ["PRIMARY_LANGUAGES"]
