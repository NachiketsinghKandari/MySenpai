"""Provider-agnostic request shapes.

A provider module exports one `build_live` for each role it supports. The
registry maps a configured provider name to that function, so the router never
branches on `"sarvam"` or `"deepgram"`. Adding a provider is one package plus
one registry entry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..settings import Settings


@dataclass(frozen=True, slots=True)
class SttRequest:
    language: str
    settings: Settings
    db: Any = None
    session: Any = None


@dataclass(frozen=True, slots=True)
class TtsRequest:
    language: str
    settings: Settings
    ledger: Any = None


__all__ = ["SttRequest", "TtsRequest"]
