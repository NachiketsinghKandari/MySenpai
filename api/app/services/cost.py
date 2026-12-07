"""What a lesson costs, measured rather than guessed.

Three providers bill a live turn: speech synthesis by character, speech
recognition by the minute of audio sent, and the reasoning model by call. The
ledger is a few counters on that path, converted to rupees with the rate card
in `Settings`. It is written to `learning_sessions.cost` when the socket closes
and logged once, so the price of a lesson is visible in production.

The point of the per-minute figure is to compare sessions of different length:
a chapter with six short questions and one with two long ones should be judged
on ₹/minute, not ₹/question.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class SessionLedger:
    started_at: float = field(default_factory=time.monotonic)
    tts_live_chars: int = 0
    tts_cached_chars: int = 0
    stt_seconds: float = 0.0
    llm_calls: int = 0

    def count_speech(self, text: str, *, cached: bool) -> None:
        size = len((text or "").strip())
        if not size:
            return
        if cached:
            self.tts_cached_chars += size
        else:
            self.tts_live_chars += size

    def count_listening(self, seconds: float) -> None:
        if seconds > 0:
            self.stt_seconds += seconds

    def count_llm(self) -> None:
        self.llm_calls += 1

    def snapshot(self, settings, stt_provider: str, elapsed_s: float | None = None) -> dict:
        minutes = max(
            1.0 / 60.0,
            (elapsed_s if elapsed_s is not None else time.monotonic() - self.started_at)
            / 60.0,
        )
        tts_rate = float(getattr(settings, "tts_inr_per_1k_chars", 2.0) or 0.0)
        stt_rate = float(
            getattr(
                settings,
                "stt_inr_per_minute_deepgram"
                if stt_provider == "deepgram"
                else "stt_inr_per_minute_sarvam",
                0.0,
            )
            or 0.0
        )
        llm_rate = float(getattr(settings, "llm_inr_per_call", 0.0) or 0.0)

        tts_inr = self.tts_live_chars / 1000.0 * tts_rate
        stt_inr = self.stt_seconds / 60.0 * stt_rate
        llm_inr = self.llm_calls * llm_rate
        total = tts_inr + stt_inr + llm_inr

        breakdown = {
            "tts": round(tts_inr, 2),
            "stt": round(stt_inr, 2),
            "llm": round(llm_inr, 2),
        }
        return {
            "minutes": round(minutes, 2),
            "inr": round(total, 2),
            "inr_per_minute": round(total / minutes, 2),
            "breakdown_inr": breakdown,
            "status": "measured",
            "tts_chars": self.tts_live_chars + self.tts_cached_chars,
            "tts_cached_chars": self.tts_cached_chars,
            "tts_live_chars": self.tts_live_chars,
            "cache_saved_inr": round(self.tts_cached_chars / 1000.0 * tts_rate, 2),
            "stt_seconds": round(self.stt_seconds, 1),
            "stt_provider": stt_provider,
            "llm_calls": self.llm_calls,
        }
