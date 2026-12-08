"""Tutor languages: one data profile per language."""

from .profile import LanguageProfile, authored_field
from .registry import (
    LANGUAGES,
    copy_for,
    hint_text,
    profile_for,
    prompt_text,
)

__all__ = [
    "LANGUAGES",
    "LanguageProfile",
    "authored_field",
    "copy_for",
    "hint_text",
    "profile_for",
    "prompt_text",
]
