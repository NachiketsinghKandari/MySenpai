"""Per-language prompt fragments and subject overlays (Phase C).

Off must restore today's four prompt strings byte-for-byte (identity);
on appends the language fragment, then the subject style overlay for
extraction only. Hints from the chosen subject win over detection.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.content import ingestion, source_split
from app.content.ingestion import (
    EXTRACT_SYSTEM,
    VISION_SYSTEM,
    extract_system_for,
    vision_system_for,
)
from app.content.language_detect import detect_language as real_detect_language
from app.content.subject_prompts import SUBJECT_OVERLAYS, subject_overlay
from app.tutor.language.registry import LANGUAGES, profile_for
from app.tutor.pedagogy import comparison as comparison_module
from app.tutor.pedagogy import coverage as coverage_module
from app.tutor.pedagogy.comparison import comparison_system_for
from app.tutor.pedagogy.coverage import coverage_system_for
from factories import settings as make_settings

HINDI_SOURCE = "Q1. भक्ति किसे कहते हैं?\nभक्ति का अर्थ ईश्वर के प्रति प्रेम है।"
HINDI_Q = "भक्ति किसे कहते हैं?"
HINDI_A = "भक्ति का अर्थ ईश्वर के प्रति प्रेम है।"
ENGLISH_SOURCE = (
    "Q1. What is photosynthesis?\n"
    "Photosynthesis is the process by which green plants make food using sunlight, "
    "carbon dioxide and water."
)
ENGLISH_Q = "What is photosynthesis?"
ENGLISH_A = (
    "Photosynthesis is the process by which green plants make food "
    "using sunlight, carbon dioxide and water."
)
HINGLISH_SOURCE = (
    "Q1. Bhakti kya hai? Bhakti ka arth hai Ishwar ke prati prem, "
    "aur vah dil se hoti hai."
)
HINGLISH_Q = "Bhakti kya hai?"
HINGLISH_A = "Bhakti ka arth hai Ishwar ke prati prem, aur vah dil se hoti hai."

FRAMING = "style only; the verbatim rules above win"


def _item(question: str, answer: str, points: list[str]) -> dict:
    return {
        "question": question,
        "answer": answer,
        "source_question": question,
        "source_answer": answer,
        "key_points": points,
    }


HINDI_ITEM = _item(HINDI_Q, HINDI_A, ["ईश्वर के प्रति प्रेम"])
ENGLISH_ITEM = _item(ENGLISH_Q, ENGLISH_A, ["green plants", "sunlight"])
HINGLISH_ITEM = _item(HINGLISH_Q, HINGLISH_A, ["Ishwar ke prati prem"])


def _capture_chat(systems: list[str], item: dict):
    async def fake_chat_json(system, user, **kwargs):
        systems.append(system)
        return {"title": "Notes", "questions": [item]}

    return fake_chat_json


# --- Off identity -------------------------------------------------------


def test_off_extract_is_core_object():
    assert extract_system_for("hi", "SCI", enabled=False) is EXTRACT_SYSTEM


def test_off_vision_is_core_object():
    assert vision_system_for("hi", enabled=False) is VISION_SYSTEM


def test_off_coverage_and_comparison_are_core_objects():
    assert coverage_system_for("hi", enabled=False) is coverage_module._SYSTEM
    assert comparison_system_for("hi", enabled=False) is comparison_module._SYSTEM


def test_off_english_is_core():
    assert extract_system_for("en", "SCI", enabled=False) == EXTRACT_SYSTEM
    assert extract_system_for("en", None, enabled=False) == EXTRACT_SYSTEM


def test_on_english_without_subject_is_core_byte_for_byte():
    assert extract_system_for("en", None, enabled=True) == EXTRACT_SYSTEM


# --- On composition ------------------------------------------------------


def test_on_hindi_extract_fragment():
    system = extract_system_for("hi", None, enabled=True)
    assert "never translate it into English or Marathi" in system


def test_on_marathi_extract_keeps_marathi_letters():
    system = extract_system_for("mr", None, enabled=True)
    assert "ळ/ऱ" in system


def test_on_hinglish_extract_and_vision_fragments():
    extract = extract_system_for("hinglish", None, enabled=True)
    assert "Roman script only" in extract
    assert "Never convert it to Devanagari" in extract
    vision = vision_system_for("hinglish", enabled=True)
    assert "never convert it to Devanagari" in vision


def test_fragment_comes_before_overlay():
    system = extract_system_for("hi", "SCI", enabled=True)
    fragment = LANGUAGES["hi"].prompt_fragments["extract"]
    assert system.index(fragment) < system.index(FRAMING)


# --- Core invariant -------------------------------------------------------


@pytest.mark.parametrize("language", ["en", "hi", "hinglish", "mr"])
@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("subject_code", [None, "SCI"])
def test_extract_keeps_core_shape(language, enabled, subject_code):
    system = extract_system_for(language, subject_code, enabled=enabled)
    assert "Return ONLY JSON" in system
    assert '"questions"' in system
    assert '"source_answer"' in system
    assert '"key_points"' in system


@pytest.mark.parametrize("language", ["en", "hi", "hinglish", "mr"])
@pytest.mark.parametrize("enabled", [True, False])
def test_coverage_and_comparison_keep_core_shape(language, enabled):
    assert '{"covered"' in coverage_system_for(language, enabled=enabled)
    assert '"action"' in comparison_system_for(language, enabled=enabled)


# --- Overlays --------------------------------------------------------------


@pytest.mark.parametrize("code", sorted(SUBJECT_OVERLAYS))
def test_every_subject_code_has_an_overlay(code):
    overlay = SUBJECT_OVERLAYS[code]
    assert overlay
    system = extract_system_for("en", code, enabled=True)
    assert overlay in system
    assert system.count(FRAMING) == 1


@pytest.mark.parametrize("code", [None, "", "XXX"])
def test_unknown_subject_code_has_no_overlay(code):
    assert subject_overlay(code) == ""
    assert extract_system_for("en", code, enabled=True) == EXTRACT_SYSTEM


def test_subject_code_is_normalised():
    assert subject_overlay("sci") == SUBJECT_OVERLAYS["SCI"]
    assert subject_overlay(" sci ") == SUBJECT_OVERLAYS["SCI"]


def test_overlay_gated_by_same_switch():
    assert SUBJECT_OVERLAYS["SCI"] not in extract_system_for("hi", "SCI", enabled=False)


# --- Unknown language / profile shape --------------------------------------


def test_unknown_language_falls_back_to_core():
    assert extract_system_for("xx", None, enabled=True) == EXTRACT_SYSTEM
    assert vision_system_for("xx", enabled=True) == VISION_SYSTEM
    assert profile_for("not-a-language").llm_label == "English"


def test_profile_shape_and_sentence_caps():
    caps = {"extract": 3, "vision": 2, "coverage": 1, "comparison": 1}
    for profile in LANGUAGES.values():
        assert profile.llm_label
        assert set(profile.prompt_fragments) == set(caps)
        for task, cap in caps.items():
            fragment = profile.prompt_fragments[task].strip()
            sentences = fragment.count(". ") + 1 if fragment else 0
            assert sentences <= cap, (profile.code, task, fragment)


def test_settings_default_fragments_on():
    assert make_settings().llm_prompt_fragments_enabled is True


# --- extract_questions integration ------------------------------------------


async def test_extract_questions_hi_with_science_overlay_every_chunk(monkeypatch):
    systems: list[str] = []
    monkeypatch.setattr(ingestion, "chat_json", _capture_chat(systems, HINDI_ITEM))

    await ingestion.extract_questions(HINDI_SOURCE, language="hi", subject_code="SCI")

    fragment = LANGUAGES["hi"].prompt_fragments["extract"]
    assert systems
    for system in systems:
        assert fragment in system
        assert FRAMING in system
        assert SUBJECT_OVERLAYS["SCI"] in system


async def test_extract_questions_detects_language_once_for_many_chunks(monkeypatch):
    page1 = f"--- Page 1 ---\n{HINDI_SOURCE}"
    page2 = f"--- Page 2 ---\n{HINDI_SOURCE}"
    source = f"{page1}\n\n{page2}"
    systems: list[str] = []
    detect_calls: list[str] = []

    def counting_detect(text):
        detect_calls.append(text)
        return real_detect_language(text)

    monkeypatch.setattr(source_split, "EXTRACT_CHUNK_CHARS", 100)
    monkeypatch.setattr(ingestion, "detect_language", counting_detect)
    monkeypatch.setattr(ingestion, "chat_json", _capture_chat(systems, HINDI_ITEM))

    await ingestion.extract_questions(source)

    assert len(detect_calls) == 1
    assert len(systems) >= 2
    fragment = LANGUAGES["hi"].prompt_fragments["extract"]
    assert all(fragment in system for system in systems)


async def test_extract_questions_english_uses_core_object(monkeypatch):
    systems: list[str] = []
    monkeypatch.setattr(ingestion, "chat_json", _capture_chat(systems, ENGLISH_ITEM))

    await ingestion.extract_questions(ENGLISH_SOURCE)

    assert systems and all(system is EXTRACT_SYSTEM for system in systems)


async def test_extract_questions_roman_hinglish_fragment(monkeypatch):
    systems: list[str] = []
    monkeypatch.setattr(ingestion, "chat_json", _capture_chat(systems, HINGLISH_ITEM))

    await ingestion.extract_questions(HINGLISH_SOURCE)

    fragment = LANGUAGES["hinglish"].prompt_fragments["extract"]
    assert systems and all(fragment in system for system in systems)


# --- Vision -------------------------------------------------------------------


async def test_transcribe_images_hi_vision_fragment(monkeypatch):
    captured: dict[str, str] = {}

    async def fake_vision(system, prompt, data, mime, **kwargs):
        captured["system"] = system
        return HINDI_SOURCE

    monkeypatch.setattr(ingestion, "vision_text", fake_vision)

    text = await ingestion.transcribe_images([(b"fake", "image/jpeg")], language="hi")

    assert LANGUAGES["hi"].prompt_fragments["vision"] in captured["system"]
    assert "Page 1" in text


async def test_transcribe_images_no_language_is_core_object(monkeypatch):
    captured: dict[str, str] = {}

    async def fake_vision(system, prompt, data, mime, **kwargs):
        captured["system"] = system
        return HINDI_SOURCE

    monkeypatch.setattr(ingestion, "vision_text", fake_vision)

    await ingestion.transcribe_images([(b"fake", "image/jpeg")])

    assert captured["system"] is VISION_SYSTEM


# --- Endpoint -------------------------------------------------------------------


def _post_extract(client, headers, data, monkeypatch, item):
    systems: list[str] = []
    monkeypatch.setattr(ingestion, "chat_json", _capture_chat(systems, item))
    response = client.post("/api/materials/extract", headers=headers, data=data)
    assert response.status_code == 200, response.text
    return systems


def test_endpoint_no_subject_hindi_text(client, headers, monkeypatch):
    systems = _post_extract(
        client, headers, {"text": HINDI_SOURCE}, monkeypatch, HINDI_ITEM
    )
    fragment = LANGUAGES["hi"].prompt_fragments["extract"]
    assert systems and all(fragment in system for system in systems)
    assert all(FRAMING not in system for system in systems)


def test_endpoint_hindi_subject_wins_over_english_text(client, headers, monkeypatch):
    systems = _post_extract(
        client,
        headers,
        {"text": ENGLISH_SOURCE, "subject_id": "sub-hindi-7"},
        monkeypatch,
        ENGLISH_ITEM,
    )
    fragment = LANGUAGES["hi"].prompt_fragments["extract"]
    assert systems and all(fragment in system for system in systems)
    assert all(SUBJECT_OVERLAYS["HIN"] in system for system in systems)


def test_endpoint_science_subject_hindi_text(client, headers, monkeypatch):
    systems = _post_extract(
        client,
        headers,
        {"text": HINDI_SOURCE, "subject_id": "sub-science-7"},
        monkeypatch,
        HINDI_ITEM,
    )
    fragment = LANGUAGES["hi"].prompt_fragments["extract"]
    assert systems and all(fragment in system for system in systems)
    assert all(SUBJECT_OVERLAYS["SCI"] in system for system in systems)


def test_endpoint_unknown_subject_is_ignored(client, headers, monkeypatch):
    systems = _post_extract(
        client,
        headers,
        {"text": HINDI_SOURCE, "subject_id": "sub-nope"},
        monkeypatch,
        HINDI_ITEM,
    )
    fragment = LANGUAGES["hi"].prompt_fragments["extract"]
    assert systems and all(fragment in system for system in systems)
    assert all(FRAMING not in system for system in systems)


def test_endpoint_vision_uses_subject_language_hint(client, headers, monkeypatch):
    vision_systems: list[str] = []

    async def fake_vision(system, prompt, data, mime, **kwargs):
        vision_systems.append(system)
        return HINDI_SOURCE

    systems: list[str] = []
    monkeypatch.setattr(ingestion, "vision_text", fake_vision)
    monkeypatch.setattr(ingestion, "chat_json", _capture_chat(systems, HINDI_ITEM))

    response = client.post(
        "/api/materials/extract",
        headers=headers,
        data={"subject_id": "sub-hindi-7"},
        files=[("files", ("page.jpg", b"\xff\xd8fake", "image/jpeg"))],
    )

    assert response.status_code == 200, response.text
    vision_fragment = LANGUAGES["hi"].prompt_fragments["vision"]
    assert vision_systems and all(vision_fragment in s for s in vision_systems)
    extract_fragment = LANGUAGES["hi"].prompt_fragments["extract"]
    assert systems and all(extract_fragment in s for s in systems)
    assert all(SUBJECT_OVERLAYS["HIN"] in s for s in systems)


# --- Coverage ---------------------------------------------------------------------


def _coverage_question():
    return SimpleNamespace(
        id="q-light",
        prompt="What are luminous objects?",
        prompt_hi="चमकीली वस्तुएँ क्या हैं?",
        expected_answer="Luminous objects give out light.",
        recall_chunks=[{"label": "objects that give out light", "accepts": []}],
    )


def _coverage_settings(*, enabled: bool):
    return SimpleNamespace(
        semantic_grader_enabled=True,
        llm_ready=True,
        semantic_grader_timeout_s=1.0,
        llm_prompt_fragments_enabled=enabled,
    )


async def test_coverage_hi_on(monkeypatch):
    captured: dict[str, str] = {}

    async def fake_chat_json(system, user, **kwargs):
        captured["system"] = system
        captured["user"] = user
        return {"covered": []}

    monkeypatch.setattr(coverage_module, "chat_json", fake_chat_json)

    await coverage_module.check_coverage(
        _coverage_question(),
        "Luminous objects are objects which glow and produce light.",
        language="hi",
        settings=_coverage_settings(enabled=True),
    )

    fragment = LANGUAGES["hi"].prompt_fragments["coverage"]
    assert fragment in captured["system"]
    assert "Language: Hindi (हिन्दी, Devanagari script)" in captured["user"]
    assert "चमकीली वस्तुएँ क्या हैं?" in captured["user"]


async def test_coverage_off(monkeypatch):
    captured: dict[str, str] = {}

    async def fake_chat_json(system, user, **kwargs):
        captured["system"] = system
        captured["user"] = user
        return {"covered": []}

    monkeypatch.setattr(coverage_module, "chat_json", fake_chat_json)

    await coverage_module.check_coverage(
        _coverage_question(),
        "Luminous objects are objects which glow and produce light.",
        language="hi",
        settings=_coverage_settings(enabled=False),
    )

    assert captured["system"] is coverage_module._SYSTEM
    assert "Language: hi\n" in captured["user"]


# --- Comparison ---------------------------------------------------------------------


def _comparison_question():
    return SimpleNamespace(
        id="q-compare",
        kind="compare",
        prompt="Distinguish between primary and secondary industry.",
        prompt_hinglish="Primary aur secondary industry mein antar batao.",
        expected_answer="Primary industry obtains a product directly from nature.",
        recall_chunks=[
            {
                "label": "primary industry obtains a product directly from nature",
                "accepts": [],
                "group": "Primary industry",
                "side": "left",
                "pair": 1,
            },
            {
                "label": "secondary industry takes that product and makes something new",
                "accepts": [],
                "group": "Secondary industry",
                "side": "right",
                "pair": 1,
            },
        ],
    )


def _comparison_settings(*, enabled: bool):
    return SimpleNamespace(
        llm_ready=True,
        semantic_grader_enabled=True,
        semantic_grader_timeout_s=0.9,
        llm_prompt_fragments_enabled=enabled,
    )


async def test_comparison_hinglish_on(monkeypatch):
    captured: dict[str, str] = {}

    async def fake_chat_json(system, user, **kwargs):
        captured["system"] = system
        captured["user"] = user
        return {"action": "listen"}

    monkeypatch.setattr(comparison_module, "chat_json", fake_chat_json)

    await comparison_module.check_comparison_mistake(
        _comparison_question(),
        "Primary industry obtains a product directly from nature.",
        language="hinglish",
        settings=_comparison_settings(enabled=True),
    )

    assert "Write say in Hinglish in Roman script only" in captured["system"]
    label = LANGUAGES["hinglish"].llm_label
    assert f"Language: {label}" in captured["user"]


async def test_comparison_off(monkeypatch):
    captured: dict[str, str] = {}

    async def fake_chat_json(system, user, **kwargs):
        captured["system"] = system
        captured["user"] = user
        return {"action": "listen"}

    monkeypatch.setattr(comparison_module, "chat_json", fake_chat_json)

    await comparison_module.check_comparison_mistake(
        _comparison_question(),
        "Primary industry obtains a product directly from nature.",
        language="hinglish",
        settings=_comparison_settings(enabled=False),
    )

    assert captured["system"] is comparison_module._SYSTEM
    assert "Language: hinglish\n" in captured["user"]
