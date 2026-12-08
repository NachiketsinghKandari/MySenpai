"""Sarvam adapter errors."""

from __future__ import annotations

from ..contracts import ProviderError


class SarvamError(ProviderError):
    """A Sarvam request or WebSocket failure."""
