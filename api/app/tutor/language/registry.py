"""The language registry.

Adding a language is one import and one tuple entry. Nothing else in the tutor
branches on a language code: the engine asks the profile for the voice, the STT
codes, the prompt field, the terminal mark and the copy.
"""

from __future__ import annotations

from typing import Any

from . import en, hi, hinglish, mr
from .profile import LanguageProfile, authored_field

_PROFILES = (
    en.PROFILE,
    hi.PROFILE,
    hinglish.PROFILE,
    mr.PROFILE,
)

LANGUAGES: dict[str, LanguageProfile] = {profile.code: profile for profile in _PROFILES}


def profile_for(language: str | None) -> LanguageProfile:
    """The profile for a language, falling back to English."""
    return LANGUAGES.get((language or "en").strip().lower(), LANGUAGES["en"])


def copy_for(language: str | None) -> dict[str, str]:
    """The authored strings for a language, falling back to English."""
    return profile_for(language).copy


def prompt_text(question: Any, language: str | None = "en") -> str:
    """The authored question in the language the child hears."""
    profile = profile_for(language)
    return authored_field(question, profile.prompt_field, language)


def hint_text(question: Any, language: str | None = "en") -> str:
    """The authored hint in the same language as the question."""
    profile = profile_for(language)
    return authored_field(question, profile.hint_field, language)


__all__ = [
    "LANGUAGES",
    "LanguageProfile",
    "authored_field",
    "copy_for",
    "hint_text",
    "profile_for",
    "prompt_text",
]
