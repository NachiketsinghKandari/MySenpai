"""Enrichment: additive variants and accepts, fill-missing only."""

from __future__ import annotations

import copy
import importlib.util
import itertools
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.content import enrichment
from app.content.enrichment import (
    enrich_question,
    enrichment_system_for,
    validate_accepts,
    validate_implied_by,
    validate_traps,
    validate_variants,
)
from app.content.ingestion import _normalize_source, _source_contains
from app.database import Base, SessionLocal
from app.database_models import Chapter, Question
from app.tutor.pedagogy.grading import find_trap
from app.tutor.pedagogy.slot_correction import merge_required_words
from factories import settings as make_settings

_spec = importlib.util.spec_from_file_location(
    "enrich_questions_cli",
    Path(__file__).resolve().parents[1] / "scripts" / "enrich_questions.py",
)
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)

PROMPT = "What do plants use to make food?"
ANSWER = "Plants use sunlight and water to make food in leaves."
KEY_POINTS = ["sunlight", "food"]
HI_VARIANT = "पौधे खाना बनाने के लिए किस चीज़ का उपयोग करते हैं?"
HINGLISH_VARIANT = "Plants khana banane ke liye kis cheez ka upyog karte hain?"
MR_VARIANT = "वनस्पती अन्न बनवण्यासाठी कशाचा वापर करतात?"
_counter = itertools.count(1)


def _chunks() -> list[dict]:
    return [
        {"label": "uses sunlight", "spoken": "sunlight", "accepts": ["sunlight"]},
        {"label": "makes food", "spoken": "food", "accepts": ["food"]},
    ]


def _ready_settings(**overrides):
    overrides.setdefault("llm_base_url", "https://llm.test")
    overrides.setdefault("llm_api_key", "llm-test-key")
    settings = make_settings(**overrides)
    assert settings.llm_ready
    return settings


def _install_fake(monkeypatch, reply):
    calls: list[dict] = []

    async def fake_chat_json(system, user, **kwargs):
        calls.append({"system": system, "user": user, "kwargs": kwargs})
        return reply(system, user) if callable(reply) else reply

    monkeypatch.setattr("app.content.enrichment.chat_json", fake_chat_json)
    return calls


def _make_row(
    *,
    language: str = "en",
    prompt: str = PROMPT,
    answer: str = ANSWER,
    chunks: list[dict] | None = None,
    key_points: list[str] | None = None,
    traps: list | None = None,
    follow_up: str | None = None,
    required_words="derived",
    variants: dict | None = None,
    kind: str = "recall",
    origin: str = "upload",
    content_version: int = 7,
) -> tuple[str, str]:
    number = next(_counter)
    chapter_id = f"chp-enrich-test-{number}"
    question_id = f"q-enrich-test-{number}"
    stored_chunks = chunks if chunks is not None else _chunks()
    stored_points = (
        key_points
        if key_points is not None
        else [str(chunk.get("spoken") or chunk.get("label")) for chunk in stored_chunks]
    )
    if required_words == "derived":
        bag = merge_required_words(answer, stored_points, ["make food"], language)
    elif required_words is None:
        bag = None
    else:
        bag = list(required_words)
    variants = variants or {}
    with SessionLocal() as db:
        db.add(
            Chapter(
                id=chapter_id,
                subject_id="sub-science-7",
                class_level="Class 7",
                title="An enrichment chapter",
                summary="",
                language=language,
                published=True,
                visibility="class",
                sort_order=90 + number,
            )
        )
        db.add(
            Question(
                id=question_id,
                chapter_id=chapter_id,
                number=1,
                kind=kind,
                prompt=prompt,
                prompt_hi=variants.get("hi"),
                prompt_hinglish=variants.get("hinglish"),
                prompt_mr=variants.get("mr"),
                expected_answer=answer,
                recall_chunks=copy.deepcopy(stored_chunks),
                key_points=list(stored_points),
                required_words=bag,
                traps=traps if traps is not None else [],
                follow_up=follow_up,
                origin=origin,
                content_version=content_version,
            )
        )
        db.commit()
    return chapter_id, question_id


def _row(question_id: str) -> dict:
    with SessionLocal() as db:
        question = db.get(Question, question_id)
        assert question is not None
        return {
            "prompt": question.prompt,
            "prompt_hi": question.prompt_hi,
            "prompt_hinglish": question.prompt_hinglish,
            "prompt_mr": question.prompt_mr,
            "expected_answer": question.expected_answer,
            "recall_chunks": copy.deepcopy(question.recall_chunks),
            "key_points": copy.deepcopy(question.key_points),
            "required_words": copy.deepcopy(question.required_words),
            "traps": copy.deepcopy(question.traps),
            "follow_up": question.follow_up,
            "origin": question.origin,
            "content_version": question.content_version,
            "kind": question.kind,
        }


async def _run(question_id: str, chapter_id: str, settings):
    with SessionLocal() as db:
        question = db.get(Question, question_id)
        chapter = db.get(Chapter, chapter_id)
        assert question is not None and chapter is not None
        return await enrich_question(db, question, chapter, settings=settings)


# --- System prompt -----------------------------------------------------------


def test_system_off_is_core_and_on_appends_fragment_and_overlay():
    assert enrichment_system_for("hi", "SCI", enabled=False) is enrichment._ENRICH_SYSTEM
    system = enrichment_system_for("hi", "SCI", enabled=True)
    assert "never translate it into English or Marathi" in system
    assert "style only; the verbatim rules above win" in system
    assert "accepts_by_chunk" in system
    # E2: the traps section is non-empty but only appended for full calls.
    assert enrichment._ENRICH_TRAPS_SECTION
    full_system = enrichment_system_for("hi", "SCI", enabled=True, full=True)
    assert "implied_by_by_chunk" in full_system
    assert "implied_by_by_chunk" not in system


# --- Variant validators --------------------------------------------------------


def test_variant_digit_lost_is_rejected():
    admitted, rejected = validate_variants(
        {"hinglish": "Plants mein panch kitne hote hain?"},
        canonical_prompt="What is 5 plus 3 in plants?",
        chapter_language="en",
        missing_languages=["hinglish"],
    )
    assert admitted == {}
    assert rejected == 1


def test_variant_wrong_script_is_rejected():
    admitted, rejected = validate_variants(
        {"hi": "Plants khana banane ke liye kya use karte hain?"},
        canonical_prompt=PROMPT,
        chapter_language="en",
        missing_languages=["hi"],
    )
    assert admitted == {} and rejected == 1
    admitted, rejected = validate_variants(
        {"hinglish": HI_VARIANT},
        canonical_prompt=PROMPT,
        chapter_language="en",
        missing_languages=["hinglish"],
    )
    assert admitted == {} and rejected == 1


def test_variant_for_chapter_language_or_present_language_is_rejected():
    admitted, rejected = validate_variants(
        {"en": "What do green plants use to make food?", "hi": HI_VARIANT},
        canonical_prompt=PROMPT,
        chapter_language="en",
        missing_languages=["hinglish", "mr"],
    )
    assert admitted == {}
    assert rejected == 2


def test_variant_identical_to_canonical_is_rejected():
    admitted, rejected = validate_variants(
        {"hinglish": PROMPT},
        canonical_prompt=PROMPT,
        chapter_language="en",
        missing_languages=["hinglish"],
    )
    assert admitted == {} and rejected == 1


def test_variant_missing_capitalized_name_for_hinglish_is_rejected():
    canonical = "What does Photosynthesis do in green plants?"
    admitted, rejected = validate_variants(
        {"hinglish": "Paudhe hariyali mein kya karte hain?"},
        canonical_prompt=canonical,
        chapter_language="en",
        missing_languages=["hinglish"],
    )
    assert admitted == {} and rejected == 1
    admitted, rejected = validate_variants(
        {"hinglish": "Photosynthesis hariyali mein kya karti hai?"},
        canonical_prompt=canonical,
        chapter_language="en",
        missing_languages=["hinglish"],
    )
    assert rejected == 0
    assert admitted["hinglish"].startswith("Photosynthesis")


def test_en_variant_is_admitted_when_it_is_missing():
    admitted, rejected = validate_variants(
        {"en": "What does Photosynthesis do in green plants?"},
        canonical_prompt="What does Photosynthesis do in plants?",
        chapter_language="hi",
        missing_languages=["en"],
    )
    assert rejected == 0
    assert admitted == {"en": "What does Photosynthesis do in green plants?"}
    assert validate_variants(
        None,
        canonical_prompt=PROMPT,
        chapter_language="en",
        missing_languages=["hi"],
    ) == ({}, 0)


# --- Accept validators ---------------------------------------------------------


def test_accept_unknown_label_rejects_every_proposed_accept():
    admitted, rejected = validate_accepts(
        [{"label": "nope", "accepts": ["sunlight rays", "bright sunlight"]}],
        chunks=_chunks(),
        chapter_language="en",
    )
    assert admitted == {}
    assert rejected == 2


def test_accept_dedup_against_label_spoken_existing_and_admitted():
    chunks = _chunks()
    chunks[0]["accepts"] = ["sunlight", "bright rays"]
    admitted, rejected = validate_accepts(
        [
            {
                "label": "uses sunlight",
                "accepts": [
                    "uses sunlight",
                    "sunlight",
                    "bright rays",
                    "sunlight rays",
                    "sunlight rays",
                ],
            }
        ],
        chunks=chunks,
        chapter_language="en",
    )
    assert admitted == {"uses sunlight": ["sunlight rays"]}
    assert rejected == 4


def test_accept_colliding_with_another_chunk_is_rejected():
    chunks = _chunks()
    chunks[1]["accepts"] = ["food", "glucose"]
    admitted, rejected = validate_accepts(
        [{"label": "uses sunlight", "accepts": ["makes food", "glucose"]}],
        chunks=chunks,
        chapter_language="en",
    )
    assert admitted == {}
    assert rejected == 2


def test_accept_without_token_share_is_rejected_in_english():
    admitted, rejected = validate_accepts(
        [{"label": "uses sunlight", "accepts": ["oxygen gas"]}],
        chunks=_chunks(),
        chapter_language="en",
    )
    assert admitted == {} and rejected == 1


def test_romanized_accept_is_admitted_for_hindi_but_not_english():
    chunks = [
        {"label": "चिमटे का उपयोग", "spoken": "चिमटा", "accepts": ["चिमटा"]}
    ]
    items = [{"label": "चिमटे का उपयोग", "accepts": ["chimta"]}]
    admitted, rejected = validate_accepts(items, chunks=chunks, chapter_language="hi")
    assert admitted == {"चिमटे का उपयोग": ["chimta"]}
    assert rejected == 0
    admitted, rejected = validate_accepts(items, chunks=chunks, chapter_language="en")
    assert admitted == {} and rejected == 1


def test_accept_cap_word_limit_and_none_spoken():
    chunks = [
        {
            "label": "uses sunlight",
            "spoken": None,
            "accepts": ["sunlight", "sun rays", "solar light", "bright light", "daylight"],
        }
    ]
    admitted, rejected = validate_accepts(
        [
            {
                "label": "uses sunlight",
                "accepts": [
                    "sunlight rays",
                    "sunlight energy",
                    "sunlight heat",
                    "uses sunlight rays every single day morning",
                ],
            }
        ],
        chunks=chunks,
        chapter_language="en",
    )
    assert admitted == {"uses sunlight": ["sunlight rays"]}
    assert rejected == 3


def test_accept_duplicate_chunk_labels_and_malformed_items():
    chunks = [
        {"label": "Uses Sunlight", "spoken": None, "accepts": ["sunlight"]},
        {"label": "uses sunlight", "spoken": None, "accepts": ["sunlight"]},
    ]
    admitted, rejected = validate_accepts(
        [{"label": "uses sunlight", "accepts": ["sunlight rays"]}],
        chunks=chunks,
        chapter_language="en",
    )
    assert admitted == {} and rejected == 1
    admitted, rejected = validate_accepts(
        [{"label": "uses sunlight", "accepts": "sunlight rays"}, 42],
        chunks=_chunks(),
        chapter_language="en",
    )
    assert admitted == {} and rejected == 2
    assert validate_accepts(None, chunks=_chunks(), chapter_language="en") == ({}, 0)


# --- Trap validators -----------------------------------------------------------

_EN_CORRECTION = "Plants use sunlight and water to make food in leaves."
HI_ANSWER = "पौधे सूर्य के प्रकाश का उपयोग करके पत्तियों में भोजन बनाते हैं।"
HI_CHUNKS = [
    {"label": "सूर्य के प्रकाश का उपयोग", "spoken": "सूर्य का प्रकाश", "accepts": ["सूर्य का प्रकाश"]},
    {"label": "पत्तियों में भोजन बनाना", "spoken": "भोजन", "accepts": ["भोजन"]},
]
HI_KEY_POINTS = ["सूर्य का प्रकाश", "भोजन"]


def _en_trap(**overrides):
    trap = {
        "wrong_claim": "Plants eat soil every day",
        "accepts": ["plants eat soil"],
        "correction": _EN_CORRECTION,
    }
    trap.update(overrides)
    return trap


def _validate_en_traps(traps):
    return validate_traps(
        traps, answer=ANSWER, chunks=_chunks(), key_points=KEY_POINTS,
        chapter_language="en",
    )


def _hi_trap(**overrides):
    trap = {
        "wrong_claim": "पौधे मिट्टी से भोजन खाते हैं",
        "accepts": ["मिट्टी से भोजन"],
        "correction": HI_ANSWER,
    }
    trap.update(overrides)
    return trap


def _validate_hi_traps(traps):
    return validate_traps(
        traps, answer=HI_ANSWER, chunks=HI_CHUNKS, key_points=HI_KEY_POINTS,
        chapter_language="hi",
    )


def test_trap_supported_wrong_claim_is_rejected():
    admitted, rejected = _validate_en_traps(
        [_en_trap(wrong_claim="Plants use sunlight and water to make food in leaves.")]
    )
    assert admitted == [] and rejected == 1
    assert _validate_en_traps(None) == ([], 0)


def test_trap_supported_accept_is_dropped_but_trap_admitted():
    admitted, rejected = _validate_en_traps(
        [_en_trap(accepts=["sunlight", "plants eat soil"])]
    )
    assert rejected == 1
    assert len(admitted) == 1
    assert admitted[0]["accepts"] == ["plants eat soil"]


def test_trap_unanchored_correction_is_rejected():
    admitted, rejected = _validate_en_traps(
        [_en_trap(correction="Green things swallow dirt underground daily")]
    )
    assert admitted == [] and rejected == 1


def test_trap_script_rules_by_chapter_language():
    admitted, rejected = _validate_hi_traps(
        [_hi_trap(correction="Paudhe suraj ki roshni se patton mein khana banate hain")]
    )
    assert admitted == [] and rejected == 1
    admitted, rejected = _validate_hi_traps(
        [_hi_trap(wrong_claim="Paudhe mitti khaate hain roz")]
    )
    assert admitted == [] and rejected == 1
    devanagari = "पौधे सूर्य के प्रकाश से भोजन बनाते हैं पत्तियों में"
    admitted, rejected = _validate_en_traps([_en_trap(correction=devanagari)])
    assert admitted == [] and rejected == 1
    admitted, rejected = validate_traps(
        [_en_trap(correction=devanagari)], answer=ANSWER, chunks=_chunks(),
        key_points=KEY_POINTS, chapter_language="hinglish",
    )
    assert admitted == [] and rejected == 1


def test_trap_hi_devanagari_anchored_is_admitted():
    admitted, rejected = _validate_hi_traps([_hi_trap()])
    assert rejected == 0
    assert len(admitted) == 1
    assert set(admitted[0]) == {"wrong_claim", "accepts", "correction"}
    assert "सूर्य के प्रकाश का उपयोग" in admitted[0]["correction"]


def test_trap_accepts_cap_dedup_and_word_limit():
    admitted, rejected = _validate_en_traps(
        [_en_trap(accepts=["eat soil", "soil food", "dirt eating", "ground food", "earth meal"])]
    )
    assert admitted[0]["accepts"] == ["eat soil", "soil food", "dirt eating", "ground food"]
    assert rejected == 1
    admitted, rejected = _validate_en_traps(
        [_en_trap(accepts=["plants eat soil every single day now daily", "eat soil"])]
    )
    assert admitted[0]["accepts"] == ["eat soil"] and rejected == 1
    admitted, rejected = _validate_en_traps(
        [_en_trap(accepts=["Plants eat soil every day", "eat soil", "eat soil"])]
    )
    assert admitted[0]["accepts"] == ["eat soil"] and rejected == 2


def test_trap_duplicate_wrong_claim_and_max_two_traps():
    admitted, rejected = _validate_en_traps([_en_trap(), _en_trap()])
    assert len(admitted) == 1 and rejected == 1
    admitted, rejected = _validate_en_traps(
        [
            _en_trap(),
            _en_trap(wrong_claim="Plants drink muddy water daily", accepts=[]),
            _en_trap(wrong_claim="Leaves breathe dust all day long", accepts=[]),
        ]
    )
    assert len(admitted) == 2 and rejected == 1


def test_admitted_hi_trap_is_unsupported_and_findable_offline():
    admitted, rejected = _validate_hi_traps([_hi_trap()])
    assert rejected == 0 and len(admitted) == 1
    trap = admitted[0]
    assert not _source_contains(trap["wrong_claim"], _normalize_source(HI_ANSWER))
    assert find_trap(admitted, trap["wrong_claim"]) is not None
    assert enrichment._script_ok(trap["correction"], "hi")
    assert any("\u0900" <= char <= "\u097f" for char in trap["correction"])


# --- Implied-by validators -----------------------------------------------------

def _point_chunks(labels, implied=None):
    implied = implied or {}
    return [
        {
            "label": label,
            "spoken": label,
            "accepts": [label],
            **({"implied_by": implied[label]} if label in implied else {}),
        }
        for label in labels
    ]


def test_implied_self_unknown_and_duplicate_targets_are_rejected():
    chunks = _point_chunks(["alpha point", "beta point"])
    assert validate_implied_by(
        [{"label": "alpha point", "implied_by": ["alpha point"]}], chunks=chunks
    ) == ({}, 1)
    assert validate_implied_by(
        [{"label": "alpha point", "implied_by": ["nope point"]}], chunks=chunks
    ) == ({}, 1)
    merged, rejected = validate_implied_by(
        [{"label": "alpha point", "implied_by": ["beta point", "beta point"]}],
        chunks=chunks,
    )
    assert merged == {"alpha point": ["beta point"]} and rejected == 1


def test_implied_cap_keeps_existing_plus_one_new_target():
    labels = ["alpha point", "beta point", "gamma point", "delta point", "epsilon point", "zeta point"]
    chunks = _point_chunks(labels, {"alpha point": ["beta point", "gamma point"]})
    merged, rejected = validate_implied_by(
        [{"label": "alpha point", "implied_by": ["delta point", "epsilon point", "zeta point"]}],
        chunks=chunks,
    )
    assert merged == {"alpha point": ["beta point", "gamma point", "delta point"]}
    assert rejected == 2


def test_implied_cycle_is_rejected_atomically():
    chunks = _point_chunks(
        ["alpha point", "beta point"], {"alpha point": ["beta point"]}
    )
    merged, rejected = validate_implied_by(
        [{"label": "beta point", "implied_by": ["alpha point"]}], chunks=chunks
    )
    assert merged == {} and rejected == 1
    assert chunks[0]["implied_by"] == ["beta point"]


def test_implied_chain_without_a_cycle_is_admitted():
    chunks = _point_chunks(["alpha point", "beta point", "gamma point"])
    merged, rejected = validate_implied_by(
        [
            {"label": "alpha point", "implied_by": ["beta point"]},
            {"label": "beta point", "implied_by": ["gamma point"]},
        ],
        chunks=chunks,
    )
    assert merged == {
        "alpha point": ["beta point"],
        "beta point": ["gamma point"],
    }
    assert rejected == 0


# --- Service -------------------------------------------------------------------


def _happy_reply(system, user):
    return {
        "variants": {"hi": HI_VARIANT, "hinglish": HINGLISH_VARIANT, "mr": MR_VARIANT},
        "accepts_by_chunk": [{"label": "uses sunlight", "accepts": ["sunlight rays"]}],
        "prompt": "A prompt enrichment must ignore.",
        "answer": "An answer enrichment must ignore.",
        "follow_up": "A follow-up enrichment must ignore.",
        "traps": [{"wrong_claim": "ignore", "correction": "ignore"}],
    }


async def test_service_happy_path_only_fills_derived_fields(monkeypatch):
    traps = [{"wrong_claim": "Plants eat soil.", "correction": "Plants make food."}]
    chapter_id, question_id = _make_row(traps=traps, follow_up="Why are leaves green?")
    before = _row(question_id)
    assert "make food" in (before["required_words"] or [])
    _install_fake(monkeypatch, _happy_reply)

    outcome = await _run(question_id, chapter_id, _ready_settings())

    assert outcome.skipped is None
    assert outcome.admitted == {"variants": 3, "accepts": 1, "traps": 0, "implied_by": 0}
    # The row already has traps, so the proposed trap is ignored and counted.
    assert outcome.rejected == {"variants": 0, "accepts": 0, "traps": 1, "implied_by": 0}
    after = _row(question_id)
    assert after["prompt_hi"] == HI_VARIANT
    assert after["prompt_hinglish"] == HINGLISH_VARIANT
    assert after["prompt_mr"] == MR_VARIANT
    assert after["prompt"] == before["prompt"]
    assert after["expected_answer"] == before["expected_answer"]
    assert after["key_points"] == before["key_points"]
    assert after["required_words"] == before["required_words"]
    assert after["traps"] == before["traps"]
    assert after["follow_up"] == before["follow_up"]
    assert after["origin"] == before["origin"]
    assert after["content_version"] == before["content_version"]
    first = after["recall_chunks"][0]
    assert first["accepts"] == ["sunlight", "sunlight rays"]
    assert after["recall_chunks"][1] == before["recall_chunks"][1]


async def test_service_skips_when_content_changes_during_the_call(monkeypatch):
    chapter_id, question_id = _make_row()

    async def mutating_chat_json(system, user, **kwargs):
        with SessionLocal() as db:
            stored = db.get(Question, question_id)
            assert stored is not None
            stored.expected_answer = "Teachers edited this in a second session."
            db.commit()
        return _happy_reply(system, user)

    monkeypatch.setattr("app.content.enrichment.chat_json", mutating_chat_json)

    outcome = await _run(question_id, chapter_id, _ready_settings())

    assert outcome.skipped == "stale"
    assert outcome.admitted == {"variants": 0, "accepts": 0, "traps": 0, "implied_by": 0}
    after = _row(question_id)
    assert after["expected_answer"] == "Teachers edited this in a second session."
    assert after["prompt_hi"] is None
    assert "sunlight rays" not in (after["recall_chunks"][0]["accepts"] or [])


async def test_service_compare_question_gets_variants_and_accepts(monkeypatch):
    chunks = [
        {
            "label": "Primary industry: obtains natural products",
            "spoken": "obtains natural products",
            "accepts": ["obtains natural products"],
            "group": "Primary industry",
            "side": "left",
            "pair": 1,
        },
        {
            "label": "Secondary industry: makes new products",
            "spoken": "makes new products",
            "accepts": ["makes new products"],
            "group": "Secondary industry",
            "side": "right",
            "pair": 1,
        },
    ]
    chapter_id, question_id = _make_row(
        prompt="Distinguish between primary industry and secondary industry.",
        answer="Primary industry: obtains natural products. Secondary industry: makes new products.",
        chunks=chunks,
        required_words=None,
        kind="compare",
    )
    before = _row(question_id)

    def reply(system, user):
        return {
            "variants": {"hinglish": "Primary aur secondary industry mein antar batao."},
            "accepts_by_chunk": [
                {
                    "label": "Secondary industry: makes new products",
                    "accepts": ["makes new products goods"],
                }
            ],
        }

    _install_fake(monkeypatch, reply)
    outcome = await _run(question_id, chapter_id, _ready_settings())

    assert outcome.admitted["variants"] == 1
    assert outcome.admitted["accepts"] == 1
    after = _row(question_id)
    assert after["prompt_hinglish"] == "Primary aur secondary industry mein antar batao."
    assert after["prompt"] == before["prompt"]
    assert after["expected_answer"] == before["expected_answer"]
    assert after["key_points"] == before["key_points"]
    assert after["required_words"] is None
    assert after["kind"] == "compare"
    second = after["recall_chunks"][1]
    assert second["side"] == "right" and second["pair"] == 1
    assert "makes new products goods" in second["accepts"]


async def test_service_recall_gains_traps_and_implied_by(monkeypatch):
    chapter_id, question_id = _make_row()
    before = _row(question_id)

    def reply(system, user):
        return {
            "variants": {"hi": HI_VARIANT, "hinglish": HINGLISH_VARIANT, "mr": MR_VARIANT},
            "accepts_by_chunk": [{"label": "uses sunlight", "accepts": ["sunlight rays"]}],
            "traps": [_en_trap()],
            "implied_by_by_chunk": [
                {"label": "makes food", "implied_by": ["uses sunlight"]}
            ],
            "follow_up": "A follow-up enrichment must ignore.",
        }

    calls = _install_fake(monkeypatch, reply)
    outcome = await _run(question_id, chapter_id, _ready_settings())

    assert outcome.admitted == {"variants": 3, "accepts": 1, "traps": 1, "implied_by": 1}
    assert outcome.rejected == {"variants": 0, "accepts": 0, "traps": 0, "implied_by": 0}
    assert calls[0]["kwargs"]["max_tokens"] == 3000
    after = _row(question_id)
    assert after["prompt"] == before["prompt"]
    assert after["expected_answer"] == before["expected_answer"]
    assert after["key_points"] == before["key_points"]
    assert after["prompt_hi"] == HI_VARIANT
    assert after["recall_chunks"][0]["accepts"] == ["sunlight", "sunlight rays"]
    assert after["recall_chunks"][1]["implied_by"] == ["uses sunlight"]
    assert len(after["traps"]) == 1
    assert set(after["traps"][0]) == {"wrong_claim", "accepts", "correction"}
    assert after["traps"][0]["wrong_claim"] == "Plants eat soil every day"
    assert after["follow_up"] == before["follow_up"]


async def test_service_existing_traps_are_preserved_when_proposal_ignored(monkeypatch):
    existing = [
        {
            "wrong_claim": "Plants get their food from the soil.",
            "accepts": ["food from soil"],
            "correction": "Plants make food in their leaves.",
        }
    ]
    chapter_id, question_id = _make_row(traps=existing)

    def reply(system, user):
        return {
            "variants": {"hi": HI_VARIANT},
            "accepts_by_chunk": [],
            "traps": [_en_trap(wrong_claim="Plants soak food through roots daily")],
        }

    _install_fake(monkeypatch, reply)
    outcome = await _run(question_id, chapter_id, _ready_settings())

    assert outcome.admitted["traps"] == 0 and outcome.rejected["traps"] == 1
    after = _row(question_id)
    assert after["prompt_hi"] == HI_VARIANT
    assert after["traps"] == existing


async def test_service_compare_ignores_traps_and_implied_by(monkeypatch):
    chunks = [
        {
            "label": "Primary industry: obtains natural products",
            "spoken": "obtains natural products",
            "accepts": ["obtains natural products"],
            "group": "Primary industry",
            "side": "left",
            "pair": 1,
        },
        {
            "label": "Secondary industry: makes new products",
            "spoken": "makes new products",
            "accepts": ["makes new products"],
            "group": "Secondary industry",
            "side": "right",
            "pair": 1,
        },
    ]
    chapter_id, question_id = _make_row(
        prompt="Distinguish between primary industry and secondary industry.",
        answer="Primary industry: obtains natural products. Secondary industry: makes new products.",
        chunks=chunks,
        required_words=None,
        kind="compare",
    )
    before = _row(question_id)

    def reply(system, user):
        return {
            "variants": {"hinglish": "Primary aur secondary industry mein antar batao."},
            "accepts_by_chunk": [],
            "traps": [_en_trap()],
            "implied_by_by_chunk": [
                {
                    "label": "Primary industry: obtains natural products",
                    "implied_by": ["Secondary industry: makes new products"],
                }
            ],
        }

    calls = _install_fake(monkeypatch, reply)
    outcome = await _run(question_id, chapter_id, _ready_settings())

    assert outcome.admitted["traps"] == 0 and outcome.admitted["implied_by"] == 0
    assert outcome.rejected["traps"] == 1 and outcome.rejected["implied_by"] == 1
    assert calls[0]["kwargs"]["max_tokens"] == 2000
    after = _row(question_id)
    assert after["prompt_hinglish"] == "Primary aur secondary industry mein antar batao."
    assert after["traps"] == []
    assert after["recall_chunks"] == before["recall_chunks"]


async def test_service_non_dict_reply_leaves_the_row_untouched(monkeypatch):
    chapter_id, question_id = _make_row()
    before = _row(question_id)
    _install_fake(monkeypatch, None)

    outcome = await _run(question_id, chapter_id, _ready_settings())

    assert outcome.skipped is None
    assert outcome.admitted == {"variants": 0, "accepts": 0, "traps": 0, "implied_by": 0}
    assert outcome.rejected == {"variants": 0, "accepts": 0, "traps": 0, "implied_by": 0}
    assert _row(question_id) == before


async def test_service_model_error_leaves_the_row_untouched(monkeypatch):
    chapter_id, question_id = _make_row()
    before = _row(question_id)

    def boom(system, user):
        raise RuntimeError("model down")

    _install_fake(monkeypatch, boom)
    outcome = await _run(question_id, chapter_id, _ready_settings())

    assert outcome.skipped == "error"
    assert outcome.admitted["variants"] == 0
    assert _row(question_id) == before


async def test_service_kill_switch_and_unready_llm_never_call_the_model(monkeypatch):
    chapter_id, question_id = _make_row()
    before = _row(question_id)
    calls = _install_fake(monkeypatch, _happy_reply)

    disabled = await _run(
        question_id, chapter_id, _ready_settings(enrichment_enabled=False)
    )
    assert disabled.skipped == "disabled"
    unready = make_settings(llm_base_url="", llm_api_key="")
    outcome = await _run(question_id, chapter_id, unready)
    assert outcome.skipped == "llm_not_ready"
    assert calls == []
    assert _row(question_id) == before


# --- Import endpoint ------------------------------------------------------------


def _login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": "meera@mysenpai.app", "password": "mysenpai123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _import_fake(monkeypatch):
    def reply(system, user):
        payload = json.loads(user)
        if "Alpha" not in payload.get("prompt", ""):
            return None
        first_label = payload["chunks"][0]["label"]
        return {
            "variants": {"hi": HI_VARIANT},
            "accepts_by_chunk": [{"label": first_label, "accepts": ["sunlight rays"]}],
        }

    calls = _install_fake(monkeypatch, reply)
    monkeypatch.setattr(
        "app.routers.materials.get_settings", lambda: _ready_settings()
    )
    return calls


def _import_payload(questions: list[dict]) -> dict:
    return {"title": "Enrichment notes", "subject_id": "sub-science-7", "questions": questions}


def test_import_enriches_questions_and_keeps_the_response_shape(client, monkeypatch):
    _import_fake(monkeypatch)
    response = client.post(
        "/api/materials/import",
        headers=_login(client),
        json=_import_payload(
            [
                {
                    "question": "What is Alpha used for in plants?",
                    "answer": ANSWER,
                    "key_points": KEY_POINTS,
                }
            ]
        ),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {
        "chapter_id",
        "title",
        "question_count",
        "image_count",
        "language",
        "warning",
        "unit_count",
    }
    assert body["question_count"] == 1
    assert body["language"] == "en"
    with SessionLocal() as db:
        stored = db.scalars(
            select(Question).where(Question.chapter_id == body["chapter_id"])
        ).one()
        assert stored.prompt_hi == HI_VARIANT
        assert stored.prompt == "What is Alpha used for in plants?"
        assert "sunlight rays" in stored.recall_chunks[0]["accepts"]


def test_import_survives_garbage_enrichment_for_one_question(client, monkeypatch):
    _import_fake(monkeypatch)
    response = client.post(
        "/api/materials/import",
        headers=_login(client),
        json=_import_payload(
            [
                {
                    "question": "What is Alpha used for in plants?",
                    "answer": ANSWER,
                    "key_points": KEY_POINTS,
                },
                {
                    "question": "What is Beta used for in plants?",
                    "answer": ANSWER,
                    "key_points": KEY_POINTS,
                },
            ]
        ),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["question_count"] == 2
    with SessionLocal() as db:
        stored = list(
            db.scalars(
                select(Question)
                .where(Question.chapter_id == body["chapter_id"])
                .order_by(Question.number)
            )
        )
    assert stored[0].prompt_hi == HI_VARIANT
    assert not stored[1].prompt_hi
    assert stored[1].prompt == "What is Beta used for in plants?"


# --- CLI ------------------------------------------------------------------------


@pytest.fixture
def tmp_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path.as_posix()}/enrich.db")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    yield factory
    engine.dispose()


_EXISTING_TRAP = {"wrong_claim": "Plants eat soil every day", "accepts": ["plants eat soil"], "correction": _EN_CORRECTION}


def _tmp_row(factory, chapter_id, question_id, prompt, *, complete=False, kind="recall", traps=None):
    with factory() as db:
        if db.get(Chapter, chapter_id) is None:
            db.add(
                Chapter(
                    id=chapter_id,
                    subject_id="sub-cli",
                    class_level="Class 7",
                    title="CLI chapter",
                    summary="",
                    language="en",
                    published=True,
                    sort_order=1,
                )
            )
            db.flush()
        db.add(
            Question(
                id=question_id,
                chapter_id=chapter_id,
                number=1,
                kind=kind,
                prompt=prompt,
                prompt_hi=HI_VARIANT if complete else None,
                prompt_hinglish=HINGLISH_VARIANT if complete else None,
                prompt_mr=MR_VARIANT if complete else None,
                expected_answer=ANSWER,
                recall_chunks=_chunks(),
                key_points=list(KEY_POINTS),
                required_words=[],
                traps=traps if traps is not None else ([_EXISTING_TRAP] if complete else []),
            )
        )
        db.commit()


def _cli_variant_reply(system, user):
    payload = json.loads(user)
    texts = {"hi": HI_VARIANT, "hinglish": HINGLISH_VARIANT, "mr": MR_VARIANT}
    return {
        "variants": {code: texts[code] for code in payload["missing_variant_languages"]},
        "accepts_by_chunk": [],
    }


async def test_cli_dry_run_counts_only_missing_and_never_calls(tmp_factory, monkeypatch):
    _tmp_row(tmp_factory, "chp-cli-1", "q-cli-1", PROMPT)
    _tmp_row(tmp_factory, "chp-cli-2", "q-cli-2", "What do roots absorb?", complete=True)
    calls = _install_fake(monkeypatch, _cli_variant_reply)
    settings = _ready_settings()

    summary = await cli.run_enrichment(
        apply=False, session_factory=tmp_factory, settings=settings
    )

    assert summary["targets"] == 1
    assert summary["applied"] == 0
    assert summary["failed"] == 0
    assert summary["dry_run"] is True
    assert summary["est_inr"] == pytest.approx(1 * settings.llm_inr_per_call)
    assert calls == []
    everything = await cli.run_enrichment(
        apply=False, all_rows=True, session_factory=tmp_factory, settings=settings
    )
    assert everything["targets"] == 2
    assert everything["est_inr"] == pytest.approx(2 * settings.llm_inr_per_call)
    with tmp_factory() as db:
        assert db.get(Question, "q-cli-1").prompt_hi is None


async def test_cli_targets_trapless_recall_not_compare(tmp_factory, monkeypatch):
    _tmp_row(tmp_factory, "chp-cli-sel-1", "q-cli-sel-1", PROMPT, complete=True, traps=[])
    _tmp_row(tmp_factory, "chp-cli-sel-2", "q-cli-sel-2", "Compare two things.", complete=True, kind="compare", traps=[])
    _tmp_row(tmp_factory, "chp-cli-sel-3", "q-cli-sel-3", "What do roots absorb?", complete=True)
    settings = _ready_settings()

    summary = await cli.run_enrichment(
        apply=False, session_factory=tmp_factory, settings=settings
    )
    assert summary["targets"] == 1
    everything = await cli.run_enrichment(
        apply=False, all_rows=True, session_factory=tmp_factory, settings=settings
    )
    assert everything["targets"] == 3


async def test_cli_apply_writes_admitted_variants(tmp_factory, monkeypatch):
    _tmp_row(tmp_factory, "chp-cli-1", "q-cli-1", PROMPT)
    _install_fake(monkeypatch, _cli_variant_reply)

    summary = await cli.run_enrichment(
        apply=True, session_factory=tmp_factory, settings=_ready_settings()
    )

    assert summary["targets"] == 1
    assert summary["applied"] == 1
    assert summary["failed"] == 0
    assert summary["admitted"]["variants"] == 3
    with tmp_factory() as db:
        stored = db.get(Question, "q-cli-1")
        assert stored.prompt_hi == HI_VARIANT
        assert stored.prompt_hinglish == HINGLISH_VARIANT
        assert stored.prompt_mr == MR_VARIANT
        assert stored.prompt == PROMPT


async def test_cli_apply_counts_a_failing_row_and_continues(tmp_factory, monkeypatch):
    _tmp_row(tmp_factory, "chp-cli-1", "q-cli-1", PROMPT)
    _tmp_row(tmp_factory, "chp-cli-1", "q-cli-2", "What does Boomword do?")

    def reply(system, user):
        if "Boomword" in user:
            raise RuntimeError("model down")
        return _cli_variant_reply(system, user)

    _install_fake(monkeypatch, reply)
    with tmp_factory() as db:
        db.get(Question, "q-cli-2").number = 2
        db.commit()

    summary = await cli.run_enrichment(
        apply=True, session_factory=tmp_factory, settings=_ready_settings()
    )

    assert summary["targets"] == 2
    assert summary["applied"] == 1
    assert summary["failed"] >= 1
    with tmp_factory() as db:
        assert db.get(Question, "q-cli-1").prompt_hi == HI_VARIANT
        assert db.get(Question, "q-cli-2").prompt_hi is None
