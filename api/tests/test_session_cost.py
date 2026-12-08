from __future__ import annotations

import pytest

from app.settings import Settings
from app.core.session_cost import SessionLedger


def test_the_ledger_turns_counters_into_rupees_per_minute():
    settings = Settings(_env_file=None)
    ledger = SessionLedger()
    ledger.count_speech("x" * 500, cached=False)
    ledger.count_speech("y" * 500, cached=True)
    ledger.count_listening(60.0)
    ledger.count_llm()
    ledger.count_llm()

    report = ledger.snapshot(settings, "deepgram", elapsed_s=120.0)

    assert report["tts_live_chars"] == 500
    assert report["tts_cached_chars"] == 500
    assert report["cache_saved_inr"] == pytest.approx(1.0)
    assert report["breakdown_inr"] == {"tts": 1.0, "stt": 0.68, "llm": 0.1}
    assert report["inr"] == pytest.approx(1.78)
    assert report["inr_per_minute"] == pytest.approx(0.89)
    assert report["minutes"] == pytest.approx(2.0)


def test_the_minute_rate_follows_the_stt_provider():
    settings = Settings(_env_file=None)
    ledger = SessionLedger()
    ledger.count_listening(60.0)

    deepgram = ledger.snapshot(settings, "deepgram", elapsed_s=60.0)
    sarvam = ledger.snapshot(settings, "sarvam", elapsed_s=60.0)

    assert deepgram["inr_per_minute"] == pytest.approx(0.68)
    assert sarvam["inr_per_minute"] == pytest.approx(0.49)


def test_an_empty_session_still_reports_a_rate():
    settings = Settings(_env_file=None)
    report = SessionLedger().snapshot(settings, "sarvam", elapsed_s=0.0)
    assert report["inr"] == 0
    assert report["inr_per_minute"] == 0
    assert report["minutes"] > 0
