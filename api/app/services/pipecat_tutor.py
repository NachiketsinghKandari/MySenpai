"""Compatibility shim for `app.tutor.engine.processor`."""

from app.tutor.engine.processor import (
    TutorProcessor,
    WebSocketTTSSink,
    pause_parts,
    same_turn_text,
)

__all__ = ["TutorProcessor", "WebSocketTTSSink", "pause_parts", "same_turn_text"]
