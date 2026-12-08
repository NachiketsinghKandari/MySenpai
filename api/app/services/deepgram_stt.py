"""Compatibility shim for `app.providers.deepgram.stt`."""

from app.providers.deepgram.stt import (
    MAX_KEYTERM_CHARS,
    MAX_KEYTERMS,
    NonFinalizingDeepgramSTT,
    build_keyterms,
    build_live,
)

__all__ = [
    "MAX_KEYTERM_CHARS",
    "MAX_KEYTERMS",
    "NonFinalizingDeepgramSTT",
    "build_keyterms",
    "build_live",
]
