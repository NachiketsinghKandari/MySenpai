"""The content track a student sees on Home.

Hinglish is a support mode, not a separate content library. An English or
Hinglish primary track therefore shows English chapters only. ``None`` keeps
legacy accounts unfiltered until they choose.
"""

from __future__ import annotations

PRIMARY_LANGUAGES = ("en", "hinglish", "hi", "mr")

_CONTENT_LANGUAGES: dict[str, tuple[str, ...]] = {
    # A hinglish-authored chapter is English-medium content with Hinglish
    # prompts. Keep it in the English track rather than stranding it.
    "en": ("en", "hinglish"),
    "hinglish": ("en", "hinglish"),
    "hi": ("hi",),
    "mr": ("mr",),
}


def content_languages_for(primary: str | None) -> tuple[str, ...]:
    """Chapter languages visible for a primary preference.

    An empty tuple means "no filter"; only an unset or unknown value reaches
    that branch, so a new account never silently sees every language.
    """
    if not primary:
        return ()
    return _CONTENT_LANGUAGES.get(primary.strip().lower(), ("en",))


__all__ = ["PRIMARY_LANGUAGES", "content_languages_for"]
