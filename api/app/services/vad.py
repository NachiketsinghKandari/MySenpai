"""Compatibility shim for `app.voice.vad`."""

from app.voice.vad import FireRedVadAnalyzer, TenVadAnalyzer, create_vad

__all__ = ["FireRedVadAnalyzer", "TenVadAnalyzer", "create_vad"]
