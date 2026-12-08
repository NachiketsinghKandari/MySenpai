"""Compatibility shim for `app.providers.deepgram.alignment`.

Tests import `_LANGUAGE_CODES` from here; it is re-exported deliberately so the
old path stays a complete alias during the move.
"""

from app.providers.deepgram.alignment import (
    ALIGNMENT_VERSION,
    ENVELOPE_VERSION,
    Alignment,
    align_wav,
    map_words,
    words_from_response,
)
from app.providers.deepgram.alignment import _LANGUAGE_CODES as _LANGUAGE_CODES

__all__ = [
    "ALIGNMENT_VERSION",
    "ENVELOPE_VERSION",
    "Alignment",
    "align_wav",
    "map_words",
    "words_from_response",
]
