"""Compatibility shim. The registry now lives in `app.tutor.language`.

New code imports `app.tutor.language`; this module keeps existing imports and
tests working while the rest of the tree moves.
"""

from app.tutor.language import (
    LANGUAGES,
    LanguageProfile,
    authored_field,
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
