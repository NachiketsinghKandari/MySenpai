from __future__ import annotations

import array
import asyncio

import pytest
from pipecat.frames.frames import (
    EndFrame,
    InterruptionFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from app.settings import Settings
from app.voice.cached_speech import CachedSpeechMixin
from app.core.session_cost import SessionLedger
from app.voice.speech_assets import SAMPLE_RATE, TTSClip, clip_duration_ms
from app.voice.word_marks import WordMarks


class Base(FrameProcessor):
    """Stands in for Sarvam: whatever reaches it was a cache miss."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.passed: list = []

    async def process_frame(self, frame, direction) -> None:
        await super().process_frame(frame, direction)
        self.passed.append(frame)


class Recorder(CachedSpeechMixin, Base):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.emitted: list = []

    async def _emit(self, frame) -> None:
        self.emitted.append(frame)


def clip(seconds: float, text: str = "hello") -> TTSClip:
    samples = array.array("h", [1200] * int(SAMPLE_RATE * seconds))
    duration = clip_duration_ms(samples, SAMPLE_RATE)
    return TTSClip(
        cache_key="test",
        text=text,
        language="en",
        sample_rate=SAMPLE_RATE,
        duration_ms=duration,
        words=WordMarks.build(
            [text], [0], text=text, duration_ms=duration, source="test"
        ),
        pcm=samples,
    )


@pytest.mark.asyncio
async def test_a_hit_plays_stored_audio_and_skips_sarvam(monkeypatch):
    stored = clip(0.06)
    calls: list[str] = []

    async def fake_lookup(text, language, settings, storage=None):
        calls.append(text)
        return stored

    monkeypatch.setattr("app.voice.cached_speech.lookup_clip", fake_lookup)
    ledger = SessionLedger()
    service = Recorder(
        app_settings=Settings(_env_file=None),
        language="en",
        ledger=ledger,
    )
    await service.process_frame(TTSSpeakFrame(text="hello"), FrameDirection.DOWNSTREAM)
    await asyncio.sleep(0.2)

    kinds = [type(frame) for frame in service.emitted]
    assert kinds[0] is TTSStartedFrame
    assert kinds[-1] is TTSStoppedFrame
    audio = [frame for frame in service.emitted if isinstance(frame, TTSAudioRawFrame)]
    assert sum(len(frame.audio) for frame in audio) == len(stored.pcm) * 2
    assert service.passed == []
    assert calls == ["hello"]
    assert ledger.tts_cached_chars == len("hello")
    assert ledger.tts_live_chars == 0
    await service.process_frame(EndFrame(), FrameDirection.DOWNSTREAM)


@pytest.mark.asyncio
async def test_a_miss_falls_through_to_the_live_service(monkeypatch):
    async def fake_lookup(text, language, settings, storage=None):
        return None

    monkeypatch.setattr("app.voice.cached_speech.lookup_clip", fake_lookup)
    ledger = SessionLedger()
    service = Recorder(
        app_settings=Settings(_env_file=None),
        language="en",
        ledger=ledger,
    )
    frame = TTSSpeakFrame(text="a name")
    await service.process_frame(frame, FrameDirection.DOWNSTREAM)
    await asyncio.sleep(0.05)

    assert service.passed == [frame]
    assert service.emitted == []
    assert ledger.tts_live_chars == len("a name")
    assert ledger.tts_cached_chars == 0


@pytest.mark.asyncio
async def test_prefetch_warms_the_cache_before_the_line_is_spoken(monkeypatch):
    stored = clip(0.06)
    calls: list[str] = []

    async def fake_lookup(text, language, settings, storage=None):
        calls.append(text)
        return stored

    monkeypatch.setattr("app.voice.cached_speech.lookup_clip", fake_lookup)
    service = Recorder(app_settings=Settings(_env_file=None), language="en")

    await service.prefetch("the full answer")

    assert calls == ["the full answer"]
    assert service._cache["the full answer"] is stored
    # Prefetch is silent: it loads audio, it does not queue a frame.
    assert service.emitted == []


@pytest.mark.asyncio
async def test_interruption_cuts_playback_without_a_false_end(monkeypatch):
    stored = clip(1.0)

    async def fake_lookup(text, language, settings, storage=None):
        return stored

    monkeypatch.setattr("app.voice.cached_speech.lookup_clip", fake_lookup)
    service = Recorder(app_settings=Settings(_env_file=None), language="en")
    await service.process_frame(TTSSpeakFrame(text="hello"), FrameDirection.DOWNSTREAM)
    await asyncio.sleep(0.08)
    interruption = InterruptionFrame()
    await service.process_frame(interruption, FrameDirection.DOWNSTREAM)
    await asyncio.sleep(0.05)

    assert not any(isinstance(frame, TTSStoppedFrame) for frame in service.emitted)
    audio_frames = [
        frame for frame in service.emitted if isinstance(frame, TTSAudioRawFrame)
    ]
    assert 1 <= len(audio_frames) < 40  # stopped well before the full second
    # The interruption itself still reaches Sarvam downstream.
    assert service.passed == [interruption]


def _lookup_into(stored: dict[str, TTSClip], monkeypatch):
    async def fake_lookup(text, language, settings, storage=None):
        return stored.get(text)

    monkeypatch.setattr("app.voice.cached_speech.lookup_clip", fake_lookup)


@pytest.mark.asyncio
async def test_cache_never_exceeds_its_byte_budget(monkeypatch):
    """Retained PCM is bounded by bytes, not just by the 64-item cap."""
    budget = 500_000
    monkeypatch.setattr("app.voice.cached_speech.CACHE_MAX_BYTES", budget)
    monkeypatch.setattr("app.voice.cached_speech.CACHE_MAX_ITEMS", 64)
    stored = {f"short-{index}": clip(0.05, f"short-{index}") for index in range(64)}
    stored.update({f"long-{index}": clip(2.0, f"long-{index}") for index in range(5)})
    _lookup_into(stored, monkeypatch)

    service = Recorder(app_settings=Settings(_env_file=None), language="en")
    for name, item in stored.items():
        assert await service._clip_for(name) is item

    retained = sum(len(item.pcm) * 2 for item in service._cache.values())
    assert retained <= budget
    assert service._cache_bytes == retained
    assert len(service._cache) <= 64

    # A clip bigger than the whole budget is played once but never retained.
    before = service._cache_bytes
    giant = clip(20.0, "giant")
    stored["giant"] = giant
    assert await service._clip_for("giant") is giant
    assert "giant" not in service._cache
    assert service._cache_bytes == before


@pytest.mark.asyncio
async def test_oversize_clip_is_not_cached(monkeypatch):
    monkeypatch.setattr("app.voice.cached_speech.CACHE_MAX_BYTES", 100_000)
    stored = {"oversized": clip(3.0, "oversized")}
    assert stored["oversized"].byte_size > 100_000
    _lookup_into(stored, monkeypatch)

    service = Recorder(app_settings=Settings(_env_file=None), language="en")
    assert await service._clip_for("oversized") is stored["oversized"]
    assert service._cache == {}
    assert service._cache_bytes == 0


@pytest.mark.asyncio
async def test_item_cap_still_applies(monkeypatch):
    monkeypatch.setattr("app.voice.cached_speech.CACHE_MAX_BYTES", 10**9)
    monkeypatch.setattr("app.voice.cached_speech.CACHE_MAX_ITEMS", 3)
    stored = {f"line-{index}": clip(0.1, f"line-{index}") for index in range(5)}
    _lookup_into(stored, monkeypatch)

    service = Recorder(app_settings=Settings(_env_file=None), language="en")
    for name in stored:
        await service._clip_for(name)

    assert list(service._cache) == ["line-2", "line-3", "line-4"]
    assert service._cache_bytes == 3 * 4_800


@pytest.mark.asyncio
async def test_lru_keeps_a_recently_replayed_short_clip(monkeypatch):
    """Byte eviction must still respect LRU: a replay survives the next insert."""
    monkeypatch.setattr("app.voice.cached_speech.CACHE_MAX_BYTES", 150_000)
    monkeypatch.setattr("app.voice.cached_speech.CACHE_MAX_ITEMS", 100)
    stored = {name: clip(1.0, name) for name in ("alpha", "bravo", "charlie", "delta")}
    _lookup_into(stored, monkeypatch)

    service = Recorder(app_settings=Settings(_env_file=None), language="en")
    for name in ("alpha", "bravo", "charlie"):
        await service._clip_for(name)
    await service._clip_for("alpha")  # replay moves alpha to the warm end
    await service._clip_for("delta")  # over the byte budget: evict the coldest

    assert "bravo" not in service._cache
    assert "alpha" in service._cache
    assert list(service._cache) == ["charlie", "alpha", "delta"]
    assert service._cache_bytes <= 150_000
