from __future__ import annotations

import array
import asyncio
import math
from pathlib import Path

import pytest
from sqlalchemy import select

from app.settings import Settings
from app.database import SessionLocal, init_db
from app.database_models import Chapter, Question, Subject, TTSAsset
from app.providers.deepgram.word_alignment import ALIGNMENT_VERSION, Alignment
from app.tutor.pedagogy.coaching import decide, remaining_message
from app.platform.object_storage import LocalObjectStorage
from app.voice.speech_assets import (
    SAMPLE_RATE,
    _registry,
    cache_key,
    encode_wav,
    ensure_asset,
    lookup_clip,
    prewarm_chapter,
    spoken_lines,
)
from app.voice.word_marks import WordMark


def _tone(seconds: float) -> array.array:
    count = int(SAMPLE_RATE * seconds)
    return array.array(
        "h",
        [int(11000 * math.sin(2 * math.pi * 190 * index / SAMPLE_RATE)) for index in range(count)],
    )


def _wav() -> bytes:
    # Two voiced runs with a clear gap, which is what the word timer anchors on.
    samples = (
        array.array("h", [0] * int(0.15 * SAMPLE_RATE))
        + _tone(0.45)
        + array.array("h", [0] * int(0.25 * SAMPLE_RATE))
        + _tone(0.4)
        + array.array("h", [0] * int(0.1 * SAMPLE_RATE))
    )
    return encode_wav(samples, SAMPLE_RATE)


@pytest.mark.asyncio
async def test_ensure_asset_stores_once_and_reuses_it(monkeypatch, tmp_path):
    init_db()
    storage = LocalObjectStorage(tmp_path)
    settings = Settings(_env_file=None)
    calls: list[str] = []

    async def fake_synthesize(text, language, settings):
        calls.append(text)
        return _wav()

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", fake_synthesize)

    text = "What is photosynthesis?"
    first = await ensure_asset(text, "en", settings, storage)
    assert first.status == "ready"
    assert first.duration_ms >= 1300
    assert first.marks_schema == 2
    assert first.words["schema"] == 2
    assert first.words["token_count"] == 3
    assert first.words["words"][0]["text"] == "What"
    assert first.words["words"][-1]["end_ms"] <= first.duration_ms
    assert calls == [text]

    second = await ensure_asset(text, "en", settings, storage)
    assert second.id == first.id
    assert calls == [text]  # no second synthesis call

    clip = await lookup_clip(text, "en", settings, storage)
    assert clip is not None
    assert clip.cache_key == cache_key(text, "en", settings)
    assert len(clip.pcm) > 0
    assert clip.words.as_dict() == first.words
    assert clip.duration_ms == first.duration_ms


@pytest.mark.asyncio
async def test_ensure_asset_prefers_the_aligned_marks(monkeypatch, tmp_path):
    init_db()
    storage = LocalObjectStorage(tmp_path)
    settings = Settings(_env_file=None)

    async def fake_synthesize(text, language, settings):
        return _wav()

    async def fake_align(text, wav, language, settings, duration_ms):
        words = text.split()
        step = max(80, duration_ms // (len(words) + 1))
        return Alignment(
            spans=[
                WordMark(
                    index=index,
                    text=word,
                    start_ms=step * (index + 1),
                    end_ms=step * (index + 2),
                )
                for index, word in enumerate(words)
            ],
            method="ordinal",
            ratio=1.0,
        )

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", fake_synthesize)
    monkeypatch.setattr("app.voice.speech_assets.align_wav", fake_align)

    text = "Align this line once?"
    asset = await ensure_asset(text, "en", settings, storage)

    assert asset.marks_source == ALIGNMENT_VERSION
    assert asset.marks_schema == 2
    assert [word["start_ms"] for word in asset.words["words"]] == [
        max(80, asset.duration_ms // 5) * (index + 1) for index in range(4)
    ]
    clip = await lookup_clip(text, "en", settings, storage)
    assert clip is not None
    assert clip.marks_source == ALIGNMENT_VERSION
    assert [word.start_ms for word in clip.words.words] == [
        max(80, asset.duration_ms // 5) * (index + 1) for index in range(4)
    ]


@pytest.mark.asyncio
async def test_a_known_text_in_another_language_is_a_different_asset(monkeypatch, tmp_path):
    init_db()
    storage = LocalObjectStorage(tmp_path)
    settings = Settings(_env_file=None)
    calls: list[str] = []

    async def fake_synthesize(text, language, settings):
        calls.append(language)
        return _wav()

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", fake_synthesize)
    text = "Photosynthesis kya hota hai?"
    english = await ensure_asset(text, "en", settings, storage)
    hindi = await ensure_asset(text, "hi", settings, storage)
    assert english.id != hindi.id
    assert calls == ["en", "hi"]


def test_spoken_lines_match_the_tutor_segments():
    question = Question(
        prompt="You have nitrogen. What about the other two?",
        expected_answer="Plants need nitrogen, phosphorus and potassium.",
        recall_chunks=[{"label": "uses sunlight"}, {"label": "makes food"}],
        key_points=[],
        traps=[],
    )
    lines = spoken_lines(question, "en")
    # The prompt keeps the same beat the live tutor inserts between sentences.
    assert lines[:2] == [
        "You have nitrogen.",
        "What about the other two?",
    ]
    assert "Think of a leaf as a kitchen." not in lines
    assert "uses sunlight" in lines
    assert "makes food" in lines
    # The coaching ladder is compiled too, not built at runtime.
    assert "uses sunlight" in lines
    assert "makes food" in lines
    assert "That's right — you explained it fully." in lines
    # No line is compiled twice.
    assert len(lines) == len(set(lines))


def test_spoken_lines_include_the_finished_correction_form():
    """`recast_chunk_message` finishes the point; compile that exact string."""
    question = Question(
        prompt="What does chlorophyll do?",
        expected_answer="It helps make food.",
        recall_chunks=[{"label": "helps make food", "spoken": "food"}],
        key_points=[],
        traps=[],
    )
    lines = spoken_lines(question, "en")

    assert "food" in lines
    assert "Food." in lines


def test_an_off_track_correction_is_the_prompt_not_the_answer():
    question = Question(
        prompt="What is photosynthesis?",
        expected_answer="Plants use sunlight and water to make food.",
        recall_chunks=[
            {"label": "uses sunlight", "cue": "What do plants catch from the sun?"},
            {"label": "makes food", "cue": ""},
            {"label": "releases oxygen", "cue": ""},
        ],
        key_points=[],
        traps=[],
    )
    compiled = set(spoken_lines(question, "en"))

    # Off-track after a landed point, the tutor gives the prompt,
    # never a bare point label and never the whole answer.
    line = remaining_message(
        question,
        landed=["uses sunlight"],
        missing=["makes food"],
        language="en",
    )
    assert line == "What is photosynthesis?"
    assert line != question.expected_answer
    assert "What about" not in line
    assert "You have" not in line
    assert line in compiled

    # Before anything is said, the tutor repeats the question. A cue question
    # is not a correction and is no longer compiled.
    opening = remaining_message(
        question,
        landed=[],
        missing=["uses sunlight"],
        language="en",
    )
    assert opening == "What is photosynthesis?"
    assert opening in compiled

    # After an attempt (attempts is remaining_message's proxy for step),
    # the tutor gives the opening words of the answer instead. That slice
    # is taken from the answer clip, so it is not a compiled standalone line.
    launched = remaining_message(
        question,
        landed=["uses sunlight"],
        missing=["makes food"],
        language="en",
        attempts=1,
    )
    assert launched == "Plants use sunlight"
    assert launched != question.expected_answer


def test_prompt_opening_prompt_assists_then_the_spent_budget_models_the_answer():
    question = Question(
        prompt="What is photosynthesis?",
        expected_answer="Plants use sunlight and water to make food and release oxygen into the air.",
        recall_chunks=[
            {"label": "uses sunlight"},
            {"label": "makes food"},
        ],
        key_points=[],
        traps=[],
    )
    compiled = set(spoken_lines(question, "en"))
    answer = "Plants use sunlight and water to make food and release oxygen into the air."
    # Off-track stalls spend one assistance each: prompt, then the opening
    # words at step 1, then the prompt again; the full answer is modelled
    # only once the shared budget is spent.
    for step, expected in (
        (0, "What is photosynthesis?"),
        (1, "Plants use sunlight"),
        (2, "What is photosynthesis?"),
    ):
        decision = decide(
            question,
            landed=[],
            missing=["makes food"],
            stage="collect",
            step=step,
            language="en",
        )
        assert decision.text == expected
        assert decision.advance is False
        if step != 1:
            assert decision.text in compiled
        # At step 1 the opening is a slice of the answer clip, like a
        # continuation, so it is not a compiled standalone line.
    answer_decision = decide(
        question,
        landed=[],
        missing=["makes food"],
        stage="collect",
        step=3,
        language="en",
    )
    assert answer_decision.text == answer
    assert answer_decision.advance is True
    assert answer_decision.text in compiled
    # On-track, the same decide() continues the child's own words with a
    # small overlap window instead of the prompt or a bare point label. The
    # window is sliced from the cached answer clip, so it is not a compiled
    # standalone line.
    continued = decide(
        question,
        landed=[],
        missing=["makes food"],
        stage="collect",
        step=0,
        language="en",
        heard="Plants use sunlight",
    )
    assert continued.text == "use sunlight and water to make food"
    assert continued.advance is False
    help_decision = decide(
        question,
        landed=[],
        missing=["makes food"],
        stage="collect",
        step=0,
        reason="explicit_help",
        language="en",
    )
    assert help_decision.text == answer
    assert "Say it with me" not in help_decision.text
    assert help_decision.text in compiled


class FakeAssetStorage:
    """Storage whose HEAD and GET can disagree, like a broken bucket.

    ``forget()`` simulates a lifecycle rule or a failed upload that removed the
    object while the database row stayed ready.
    """

    backend = "fake"
    enabled = True

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.exists_keys: set[str] = set()
        self.puts = 0
        self.deletes = 0

    async def put_file(self, key, path, content_type="audio/wav"):
        self.objects[key] = Path(path).read_bytes()
        self.exists_keys.add(key)
        self.puts += 1

    async def get_bytes(self, key):
        if key not in self.exists_keys:
            return None
        return self.objects.get(key)

    async def exists(self, key):
        return key in self.exists_keys

    async def delete(self, key):
        self.objects.pop(key, None)
        self.exists_keys.discard(key)
        self.deletes += 1

    def forget(self) -> None:
        self.objects.clear()
        self.exists_keys.clear()

    def local_path(self, key):
        return None

    def presigned_get_url(self, key, expires_s=3600):
        return None

    def presigned_put_url(self, key, content_type, expires_s=900):
        return None


def _second_take_wav() -> bytes:
    """The same line read slower, so a repair visibly refreshes the row."""
    samples = (
        array.array("h", [0] * int(0.15 * SAMPLE_RATE))
        + _tone(0.45)
        + array.array("h", [0] * int(0.25 * SAMPLE_RATE))
        + _tone(0.9)
        + array.array("h", [0] * int(0.1 * SAMPLE_RATE))
    )
    return encode_wav(samples, SAMPLE_RATE)


def _rows_for(settings: Settings, text: str, language: str = "en") -> list[TTSAsset]:
    key = cache_key(text, language, settings)
    with SessionLocal() as db:
        return list(db.scalars(select(TTSAsset).where(TTSAsset.cache_key == key)).all())


@pytest.mark.asyncio
async def test_two_concurrent_ensure_asset_calls_pay_once(monkeypatch):
    """Two callers for one line share one synth, one row and one object."""
    init_db()
    settings = Settings(_env_file=None)
    storage = FakeAssetStorage()
    calls = 0
    entered = asyncio.Event()
    release = asyncio.Event()

    async def fake_synthesize(text, language, settings):
        nonlocal calls
        calls += 1
        entered.set()
        await release.wait()
        return _wav()

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", fake_synthesize)

    text = "Concurrent single flight probe?"
    first = asyncio.create_task(ensure_asset(text, "en", settings, storage))
    await asyncio.wait_for(entered.wait(), timeout=2)
    second = asyncio.create_task(ensure_asset(text, "en", settings, storage))
    await asyncio.sleep(0.05)  # give the second caller time to reach the lock
    release.set()
    rows = await asyncio.gather(first, second)

    assert calls == 1
    assert len({row.id for row in rows}) == 1
    assert storage.puts == 1
    stored = _rows_for(settings, text)
    assert len(stored) == 1
    assert stored[0].id == rows[0].id


@pytest.mark.asyncio
async def test_concurrent_different_lines_both_compile(monkeypatch):
    """The single-flight lock is per key, not one global compile lock."""
    init_db()
    settings = Settings(_env_file=None)
    storage = FakeAssetStorage()
    calls = 0
    entered = {"Parallel line alpha?": asyncio.Event(), "Parallel line bravo?": asyncio.Event()}
    release = asyncio.Event()

    async def fake_synthesize(text, language, settings):
        nonlocal calls
        calls += 1
        entered[text].set()
        await release.wait()
        return _wav()

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", fake_synthesize)

    first_text = "Parallel line alpha?"
    second_text = "Parallel line bravo?"
    first = asyncio.create_task(ensure_asset(first_text, "en", settings, storage))
    second = asyncio.create_task(ensure_asset(second_text, "en", settings, storage))
    try:
        await asyncio.wait_for(
            asyncio.gather(*(event.wait() for event in entered.values())),
            timeout=2,
        )
    finally:
        release.set()
        rows = await asyncio.gather(first, second)

    assert calls == 2
    assert rows[0].id != rows[1].id
    assert storage.puts == 2
    assert len(_rows_for(settings, first_text)) == 1
    assert len(_rows_for(settings, second_text)) == 1


@pytest.mark.asyncio
async def test_ensure_asset_repairs_a_ready_row_with_a_missing_object(monkeypatch, caplog):
    """A ready row whose object vanished is recompiled in place."""
    init_db()
    settings = Settings(_env_file=None)
    storage = FakeAssetStorage()
    takes = [_wav(), _second_take_wav()]
    calls = 0

    async def fake_synthesize(text, language, settings):
        nonlocal calls
        audio = takes[min(calls, len(takes) - 1)]
        calls += 1
        return audio

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", fake_synthesize)

    text = "Repair this ready row?"
    first = await ensure_asset(text, "en", settings, storage)
    original_words = first.words
    original_bytes = first.byte_size
    original_duration = first.duration_ms
    object_key = first.object_key

    storage.forget()
    assert not await storage.exists(object_key)

    with caplog.at_level("INFO", logger="app.voice.speech_assets"):
        repaired = await ensure_asset(text, "en", settings, storage)

    assert calls == 2
    assert repaired.id == first.id
    assert repaired.status == "ready"
    assert repaired.object_key == object_key
    assert await storage.exists(object_key)
    assert repaired.duration_ms != original_duration
    assert repaired.byte_size != original_bytes
    assert repaired.words != original_words
    assert any("tts_asset_repaired" in record.message for record in caplog.records)

    stored = _rows_for(settings, text)
    assert len(stored) == 1
    assert stored[0].id == first.id
    assert stored[0].duration_ms == repaired.duration_ms


@pytest.mark.asyncio
async def test_lookup_missing_object_is_a_miss_without_synthesis(monkeypatch):
    """The read path never pays for a repair; only the compile path does."""
    init_db()
    settings = Settings(_env_file=None)
    storage = FakeAssetStorage()
    calls = 0

    async def fake_synthesize(text, language, settings):
        nonlocal calls
        calls += 1
        return _wav()

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", fake_synthesize)

    text = "Read path stays read only?"
    asset = await ensure_asset(text, "en", settings, storage)
    storage.forget()

    assert await lookup_clip(text, "en", settings, storage) is None
    assert calls == 1
    stored = _rows_for(settings, text)
    assert len(stored) == 1
    assert stored[0].object_key == asset.object_key


@pytest.mark.asyncio
async def test_dry_run_reports_a_broken_row_as_missing(monkeypatch):
    """Prewarm must see a row with no object as missing, then repair it."""
    init_db()
    settings = Settings(_env_file=None)
    storage = FakeAssetStorage()
    calls = 0

    async def fake_synthesize(text, language, settings):
        nonlocal calls
        calls += 1
        return _wav()

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", fake_synthesize)

    text = "Prewarm repair line."
    chapter_id = "chp-prewarm-repair"
    with SessionLocal() as db:
        if db.get(Subject, "sub-prewarm-repair") is None:
            db.add(
                Subject(
                    id="sub-prewarm-repair",
                    name="Repair test",
                    code="REPAIR",
                    class_level="7",
                )
            )
            db.flush()
        if db.get(Chapter, chapter_id) is None:
            db.add(
                Chapter(
                    id=chapter_id,
                    subject_id="sub-prewarm-repair",
                    class_level="7",
                    title="Repair test",
                    language="en",
                )
            )
            db.add(
                Question(
                    id="q-prewarm-repair",
                    chapter_id=chapter_id,
                    number=1,
                    prompt="ignored by the spoke-lines fake",
                    expected_answer="",
                )
            )
            db.commit()
    monkeypatch.setattr(
        "app.voice.speech_assets.spoken_lines",
        lambda question, language: [text],
    )

    asset = await ensure_asset(text, "en", settings, storage)
    storage.forget()

    dry = await prewarm_chapter(chapter_id, settings, storage, dry_run=True)
    assert dry["missing"] == 1
    assert dry["compiled"] == 0
    assert calls == 1
    assert not await storage.exists(asset.object_key)

    repaired = await prewarm_chapter(chapter_id, settings, storage)
    assert repaired["missing"] == 1
    assert repaired["compiled"] == 1
    assert repaired["failed"] == []
    assert calls == 2
    assert await storage.exists(asset.object_key)

    stored = _rows_for(settings, text)
    assert len(stored) == 1
    assert stored[0].id == asset.id


def test_asset_identity_changes_the_key(monkeypatch):
    """Every input that changes how a line sounds changes its key."""
    text = "The same line."
    base = Settings(_env_file=None)
    base_key = cache_key(text, "en", base)

    # Whitespace is not part of the identity.
    assert cache_key("  The   same line. ", "en", base) == base_key
    # Voice, language code, model and pace are.
    assert cache_key(text, "xx", Settings(_env_file=None, sarvam_tts_speaker="other_voice")) != cache_key(
        text, "xx", base
    )
    assert cache_key(text, "xx", Settings(_env_file=None, sarvam_tts_language="bn-IN")) != cache_key(
        text, "xx", base
    )
    assert cache_key(text, "en", Settings(_env_file=None, sarvam_tts_model="bulbul:v5")) != base_key
    assert cache_key(text, "en", Settings(_env_file=None, sarvam_tts_pace=0.8)) != base_key
    # And so is the asset format version.
    monkeypatch.setattr("app.voice.speech_assets.ASSET_VERSION", "wav24-v2")
    assert cache_key(text, "en", base) != base_key


@pytest.mark.asyncio
async def test_cancelled_compile_releases_its_lock(monkeypatch):
    """A cancelled synthesis must not leak a per-key lock or block a retry."""
    init_db()
    settings = Settings(_env_file=None)
    storage = FakeAssetStorage()
    entered = asyncio.Event()

    async def slow_synthesize(text, language, settings):
        entered.set()
        await asyncio.sleep(30)
        return _wav()

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", slow_synthesize)

    text = "Cancelled compile probe?"
    task = asyncio.create_task(ensure_asset(text, "en", settings, storage))
    await asyncio.wait_for(entered.wait(), timeout=2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    registry = _registry()
    assert registry.locks == {}
    assert registry.waiters == {}

    async def fast_synthesize(text, language, settings):
        return _wav()

    monkeypatch.setattr("app.voice.speech_assets.synthesize_wav", fast_synthesize)
    asset = await ensure_asset(text, "en", settings, storage)
    assert asset.status == "ready"


def test_slice_pcm_clamps_to_the_stored_clip():
    from app.voice.speech_assets import TTSClip
    from app.voice.word_marks import WordMarks

    samples = array.array("h", [0] * SAMPLE_RATE)
    marks = WordMarks.build(
        ["one", "two"],
        [0, 500],
        text="one two",
        duration_ms=1000,
        source=ALIGNMENT_VERSION,
    )
    clip = TTSClip(
        cache_key="k",
        text="one two",
        language="en",
        sample_rate=SAMPLE_RATE,
        duration_ms=1000,
        words=marks,
        pcm=samples,
        marks_source=ALIGNMENT_VERSION,
    )

    sliced = clip.slice_pcm(200, 700)
    assert 0 < len(sliced.pcm) < len(samples)
    assert abs(sliced.duration_ms - 500) <= 2

    past_end = clip.slice_pcm(900, 5000)
    assert past_end.pcm
    assert past_end.duration_ms <= clip.duration_ms
