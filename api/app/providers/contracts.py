"""The contracts every speech provider adapter implements.

Provider packages export builders that satisfy these protocols. The registry
maps a configured name to a builder, so the transport never imports a vendor.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from pipecat.processors.frame_processor import FrameProcessor

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from ..core.session_cost import SessionLedger
    from ..database_models import LearningSession
    from ..settings import Settings


MAX_TTS_CHARS = 2400


class ProviderError(RuntimeError):
    """An adapter failure that callers can log and map to an HTTP status."""


@dataclass(frozen=True, slots=True)
class SttRequest:
    language: str
    settings: Settings
    db: Session | None = None
    session: LearningSession | None = None


@dataclass(frozen=True, slots=True)
class TtsRequest:
    language: str
    settings: Settings
    ledger: SessionLedger | None = None


LiveSttBuilder = Callable[[SttRequest], FrameProcessor]
LiveTtsBuilder = Callable[[TtsRequest], FrameProcessor]


class ReadbackVoice(Protocol):
    """A one-shot voice for surfaces with no live session."""

    media_type: str
    cacheable: bool

    async def synthesize(
        self, text: str, language: str = "en"
    ) -> tuple[bytes, str]: ...

    def stream(self, text: str, language: str = "en") -> AsyncIterator[bytes]: ...


ReadbackTtsBuilder = Callable[["Settings"], ReadbackVoice]

__all__ = [
    "LiveSttBuilder",
    "LiveTtsBuilder",
    "MAX_TTS_CHARS",
    "ProviderError",
    "ReadbackTtsBuilder",
    "ReadbackVoice",
    "SttRequest",
    "TtsRequest",
]
