"""Compatibility shim for `app.voice.timing`."""

from app.voice.timing import word_spans, word_starts_from_pcm

__all__ = ["word_spans", "word_starts_from_pcm"]
