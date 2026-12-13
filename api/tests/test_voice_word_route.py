from __future__ import annotations

import array
import asyncio
import tempfile
from pathlib import Path

from sqlalchemy import delete, select

from app.settings import get_settings
from app.database import SessionLocal
from app.database_models import Chapter, Question, TTSAsset, new_id
from app.platform.object_storage import get_object_storage
from app.voice.speech_assets import (
    SAMPLE_RATE,
    asset_key,
    cache_key,
    encode_wav,
)
from app.voice.word_marks import text_sha256


def _legacy(words: list[str], duration_ms: int) -> list[dict]:
    step = duration_ms // len(words)
    return [
        {"i": index, "w": word, "s": index * step, "e": (index + 1) * step}
        for index, word in enumerate(words)
    ]


def _store_clip(text: str, words: list[dict], *, duration_ms: int = 1600) -> None:
    settings = get_settings()
    key = cache_key(text, "en", settings)
    object_key = asset_key(key)
    samples = array.array("h", [6000] * int(SAMPLE_RATE * duration_ms / 1000))
    wav = encode_wav(samples, SAMPLE_RATE)
    storage = get_object_storage()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "clip.wav"
        path.write_bytes(wav)
        asyncio.run(storage.put_file(object_key, path, "audio/wav"))

    with SessionLocal() as db:
        db.execute(delete(TTSAsset).where(TTSAsset.cache_key == key))
        db.add(
            TTSAsset(
                id=new_id("tts"),
                cache_key=key,
                text=text,
                language="en",
                voice="test-voice",
                model="test-model",
                pace=1.0,
                object_key=object_key,
                storage_backend=storage.backend,
                media_type="audio/wav",
                sample_rate=SAMPLE_RATE,
                duration_ms=0,  # deliberately stale: PCM must win
                byte_size=len(wav),
                words=words,
                marks_source="envelope-v1",
                marks_schema=1,
                status="ready",
            )
        )
        db.commit()


def _replace_marks(text: str, words: list[dict]) -> None:
    settings = get_settings()
    key = cache_key(text, "en", settings)
    with SessionLocal() as db:
        row = db.scalar(select(TTSAsset).where(TTSAsset.cache_key == key))
        assert row is not None
        row.words = words
        row.marks_schema = 1
        db.commit()


def _delete_clip(text: str) -> None:
    settings = get_settings()
    key = cache_key(text, "en", settings)
    with SessionLocal() as db:
        db.execute(delete(TTSAsset).where(TTSAsset.cache_key == key))
        db.commit()


def test_voice_word_serves_first_middle_and_last_from_a_legacy_row(client, headers):
    with SessionLocal() as db:
        question = db.get(Question, "q-stomata")
        assert question is not None
        text = question.prompt
        question_id = question.id

    words = text.split()
    duration_ms = 1600
    _store_clip(text, _legacy(words, duration_ms), duration_ms=duration_ms)
    try:
        for index in (0, len(words) // 2, len(words) - 1):
            response = client.get(
                "/api/voice/word",
                params={
                    "question_id": question_id,
                    "index": index,
                    "language": "en",
                },
                headers=headers,
            )
            assert response.status_code == 200, response.text
            assert response.headers["content-type"] == "audio/wav"
            assert response.headers["cache-control"] == "private, max-age=0, must-revalidate"
            assert response.headers["etag"] == f'"{text_sha256(text)}"'

        first = client.get(
            "/api/voice/word",
            params={"question_id": question_id, "index": 0, "language": "en"},
            headers=headers,
        )
        cached = client.get(
            "/api/voice/word",
            params={"question_id": question_id, "index": 0, "language": "en"},
            headers={**headers, "If-None-Match": first.headers["etag"]},
        )
        assert cached.status_code == 304

        out_of_range = client.get(
            "/api/voice/word",
            params={
                "question_id": question_id,
                "index": len(words),
                "language": "en",
            },
            headers=headers,
        )
        assert out_of_range.status_code == 404

        _replace_marks(text, [{"i": 1, "w": words[0], "s": 0, "e": 200}])
        corrupt = client.get(
            "/api/voice/word",
            params={"question_id": question_id, "index": 0, "language": "en"},
            headers=headers,
        )
        assert corrupt.status_code == 404
        assert "word-mark upgrade" in corrupt.json()["detail"]
    finally:
        _delete_clip(text)


def test_voice_word_requires_a_visible_chapter(client, headers):
    """Word audio follows chapter visibility, not just sign-in."""
    with SessionLocal() as db:
        question = db.get(Question, "q-stomata")
        assert question is not None
        chapter_id = question.chapter_id
        chapter = db.get(Chapter, chapter_id)
        assert chapter is not None
        chapter.published = False
        db.commit()
    try:
        response = client.get(
            "/api/voice/word",
            params={"question_id": "q-stomata", "index": 0, "language": "en"},
            headers=headers,
        )
        assert response.status_code == 404
    finally:
        with SessionLocal() as db:
            chapter = db.get(Chapter, chapter_id)
            assert chapter is not None
            chapter.published = True
            db.commit()
