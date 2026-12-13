"""Slot correction: literal fires and literal non-fires.

Expected strings and indices are written out in full. They are never
computed by calling the code under test, except where a test guards an
invariant of a data list instead of its literal contents.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker

from app.database_models import Chapter, Question, Subject
from app.tutor.pedagogy.slot_correction import (
    _FUSED_SUFFIXES,
    _is_slot_stop,
    derive_required_words,
    detect_slot_correction,
    merge_required_words,
    required_words_for,
    slot_stopwords_for,
)
from app.tutor.text_utils import STOPWORDS

ANSWER = (
    "Photosynthesis is the process in which green plants use sunlight, "
    "carbon dioxide and water to make their own food, which is glucose, "
    "and release oxygen."
)
# Token indices in ANSWER:
#   0 Photosynthesis  1 is        2 the         3 process    4 in
#   5 which           6 green     7 plants      8 use        9 sunlight,
#  10 carbon         11 dioxide  12 and        13 water     14 to
#  15 make           16 their     17 own        18 food,     19 which
#  20 is             21 glucose,  22 and        23 release   24 oxygen.
KEY_POINTS = ["food-making", "sunlight", "carbon dioxide", "water", "glucose", "oxygen release"]

FULL = (
    "Photosynthesis is the process in which green plants use sunlight, "
    "carbon dioxide and water to make their own food, which is glucose, "
    "and release oxygen."
)


def _question(**overrides) -> SimpleNamespace:
    fields = {
        "id": "q-photosynthesis",
        "expected_answer": ANSWER,
        "key_points": list(KEY_POINTS),
        "traps": [],
        "kind": "recall",
        "recall_chunks": [],
        "required_words": None,
    }
    fields.update(overrides)
    return SimpleNamespace(**fields)


def test_missing_green_fires_with_the_literal_recast_span():
    heard = (
        "Photosynthesis is the process in which plants use sunlight, "
        "carbon dioxide and water to make their own food, which is glucose, "
        "and release oxygen."
    )

    result = detect_slot_correction(_question(), heard)

    assert result is not None
    assert (result.span.start, result.span.end, result.span.text) == (
        2,
        9,
        "the process in which green plants use",
    )
    assert result.line == "the process in which green plants use"
    assert result.bag_token == "green"
    assert result.sentence_index == 0


def test_missing_carbon_dioxide_fires_with_the_phrase_slot():
    heard = (
        "Photosynthesis is the process in which green plants use sunlight "
        "and water to make their own food, which is glucose, and release oxygen."
    )

    result = detect_slot_correction(_question(), heard)

    assert result is not None
    assert (result.span.start, result.span.end, result.span.text) == (
        9,
        16,
        "sunlight, carbon dioxide and water to make",
    )
    assert result.line == "sunlight, carbon dioxide and water to make"
    assert result.bag_token == "carbon dioxide"
    assert result.sentence_index == 0


def test_missing_slot_in_a_later_sentence_reports_that_sentence():
    question = _question(
        expected_answer="Stomata are tiny pores. They control gas exchange and water vapour loss.",
        key_points=[],
    )
    heard = "Stomata are tiny pores. They control gas exchange and vapour loss."

    result = detect_slot_correction(question, heard)

    assert result is not None
    assert (result.span.start, result.span.end, result.span.text) == (
        7,
        12,
        "exchange and water vapour loss.",
    )
    assert result.bag_token == "water"
    assert result.sentence_index == 1


def test_a_substituted_word_in_the_gap_does_not_fire():
    heard = (
        "Photosynthesis is the process in which tall plants use sunlight, "
        "carbon dioxide and water to make their own food, which is glucose, "
        "and release oxygen."
    )

    assert detect_slot_correction(_question(), heard) is None


def test_missing_only_which_their_and_own_does_not_fire():
    heard = (
        "Photosynthesis is the process in green plants use sunlight, "
        "carbon dioxide and water to make food which is glucose and release oxygen."
    )

    assert detect_slot_correction(_question(), heard) is None


def test_a_stall_ending_at_in_which_does_not_fire():
    assert detect_slot_correction(_question(), "Photosynthesis is the process in which") is None


def test_the_slot_word_later_in_the_buffer_does_not_fire():
    heard = FULL[:-1] + " green."

    assert detect_slot_correction(_question(), heard) is None


def test_a_trap_suppresses_the_correction():
    question = _question(
        traps=[
            {
                "wrong_claim": "Plants get their food from the soil.",
                "accepts": ["plants get food from soil"],
                "correction": "Plants make food in their leaves.",
            }
        ]
    )
    heard = (
        "Photosynthesis is the process in which plants use sunlight. "
        "Plants get food from soil."
    )

    assert detect_slot_correction(question, heard) is None


def test_a_negator_in_the_gap_does_not_fire():
    heard = (
        "Photosynthesis is the process in which not plants use sunlight, "
        "carbon dioxide and water to make their own food, which is glucose, "
        "and release oxygen."
    )

    assert detect_slot_correction(_question(), heard) is None


def test_fewer_than_three_words_does_not_fire():
    assert detect_slot_correction(_question(), "green plants") is None


def test_less_than_two_anchors_before_the_slot_does_not_fire():
    question = _question(expected_answer="Alpha beta gamma delta epsilon zeta.", key_points=[])
    heard = "Alpha gamma delta epsilon zeta."

    assert detect_slot_correction(question, heard) is None


def test_a_complete_recitation_does_not_fire():
    assert detect_slot_correction(_question(), FULL) is None


def test_q1_derivation_contains_and_excludes_per_contract():
    bag = derive_required_words(ANSWER, KEY_POINTS)

    for expected in ["green", "carbon dioxide", "glucose", "sunlight", "oxygen"]:
        assert expected in bag
    for excluded in ["which", "their", "own", "the", "is"]:
        assert excluded not in bag


def test_digit_bearing_tokens_are_always_eligible():
    bag = derive_required_words("Plants absorb co2 and release o2.", [])

    assert "co2" in bag
    assert "o2" in bag


def test_language_auto_detects_devanagari_glue():
    bag = derive_required_words("पौधे सूर्य के प्रकाश से अपना भोजन बनाते हैं।", [])

    assert "भोजन" in bag
    for excluded in ["के", "से", "अपना", "हैं"]:
        assert excluded not in bag


def test_fused_suffix_list_is_combined_and_longest_first():
    """The matcher relies on one merged list, ordered longest first.

    The exact membership is language-profile data; what this guards is the
    invariant: no duplicates, descending length, and every entry recognised
    by _is_slot_stop as a fused suffix rather than an exact stop.
    """
    suffixes = set(_FUSED_SUFFIXES)
    assert len(suffixes) == len(_FUSED_SUFFIXES)
    # Hindi and Marathi postpositions share the one tuple.
    assert {"में", "को", "द्वारा"} <= suffixes
    assert {"मध्ये", "पासून", "साठी"} <= suffixes

    lengths = [len(suffix) for suffix in _FUSED_SUFFIXES]
    assert lengths == sorted(lengths, reverse=True)

    # Longest wins: whenever one entry is the tail of another, the longer
    # one is tried first.
    positions = {suffix: index for index, suffix in enumerate(_FUSED_SUFFIXES)}
    for longer in _FUSED_SUFFIXES:
        for shorter in _FUSED_SUFFIXES:
            if longer != shorter and longer.endswith(shorter):
                assert positions[longer] < positions[shorter], (longer, shorter)

    # A four-codepoint stem clears the fused-match floor, so each entry is
    # reachable through _is_slot_stop with no exact stops configured.
    for suffix in _FUSED_SUFFIXES:
        assert _is_slot_stop(f"शब्द{suffix}", set()), suffix


def test_is_slot_stop_exact_match_uses_module_normalization():
    # Explicit stops sets: these cases do not depend on profile glue.
    assert _is_slot_stop("का", {"का"})
    assert _is_slot_stop("The", {"the"})
    # Punctuation is stripped by the same normalize() derive applies.
    assert _is_slot_stop("आवाजाची।", set())
    assert not _is_slot_stop("plants", {"the"})


def test_is_slot_stop_fused_suffixes_with_a_stem_of_at_least_four():
    for token in [
        "आवाजाची",
        "कुत्र्याचे",
        "शब्दासाठी",
        "शब्दापासून",
        "किताबद्वारा",
        "किताबकी",
        "शब्दात",
    ]:
        assert _is_slot_stop(token, set()), token


def test_is_slot_stop_keeps_short_stems_and_suffix_free_words():
    # लड़की is ल + ड + ़ + क + ी (5 codepoints); the stem लड़ before the
    # की suffix is 3 codepoints, below the four-codepoint floor, so the
    # word stays content even when की itself is a stop.
    assert not _is_slot_stop("लड़की", {"की"})
    # भारत is भ + ा + र + त (4 codepoints); the stem before त is 3.
    assert not _is_slot_stop("भारत", set())
    assert not _is_slot_stop("पाणी", set())
    assert not _is_slot_stop("आवाज", set())
    # A bare suffix has a zero-length stem: not fused, only exact glue.
    assert not _is_slot_stop("द्वारा", set())


def test_derive_excludes_fused_tokens_but_keeps_short_stem_words():
    answer = "आवाजाची कुत्र्याचे लड़की पाणी भोजन"

    for language in (None, "hi", "mr"):
        bag = derive_required_words(answer, [], language)
        assert "आवाजाची" not in bag
        assert "कुत्र्याचे" not in bag
        assert "लड़की" in bag
        assert "पाणी" in bag
        assert "भोजन" in bag


def test_derive_excludes_plain_postpositions_and_fused_tokens():
    bag = derive_required_words(
        "लड़की का कुत्र्याचे पाणी की आवाजाची भोजन में खाती से है को",
        [],
        None,
    )

    assert bag == ["लड़की", "पाणी", "भोजन", "खाती"]


def test_derive_drops_keypoint_phrase_made_only_of_fused_tokens():
    bag = derive_required_words(
        "आवाजाची कुत्र्याचे लड़की पाणी",
        ["आवाजाची कुत्र्याचे"],
        None,
    )

    assert bag == ["लड़की", "पाणी"]


def test_merge_required_words_excludes_phrase_ending_in_fused_token():
    merged = merge_required_words(
        "लड़की पाणी आवाजाची सुनो भोजन खाती है",
        [],
        ["पाणी आवाजाची", "भोजन खाती"],
        None,
    )

    assert "पाणी आवाजाची" not in merged
    assert "आवाजाची" not in merged
    assert "भोजन खाती" in merged


def test_slot_stopwords_per_language_without_mutating_stopwords():
    before = set(STOPWORDS)

    english = slot_stopwords_for("en")
    hindi = slot_stopwords_for("hi")
    marathi = slot_stopwords_for("mr")
    english.add("sentinel-mutation")

    assert {"own", "them", "when", "where", "the", "is", "which", "their"} <= english - {"sentinel-mutation"}
    assert "अपना" in hindi
    assert "own" not in hindi
    assert "आपला" in marathi
    assert "own" not in marathi
    assert STOPWORDS == before
    assert "sentinel-mutation" not in STOPWORDS


def test_stored_bag_wins_and_none_falls_back_to_derivation():
    derived = derive_required_words(ANSWER, KEY_POINTS)

    assert required_words_for(_question(required_words=None)) == derived
    assert required_words_for(_question(required_words=[])) == derived
    assert required_words_for(_question(required_words=["green", "carbon dioxide"])) == [
        "green",
        "carbon dioxide",
    ]


def _load_backfill_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "backfill_required_words.py"
    spec = importlib.util.spec_from_file_location("backfill_required_words", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_backfill_dry_run_apply_and_idempotence(tmp_path):
    backfill = _load_backfill_module()
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'backfill.db'}")
    Question.__table__.create(engine)
    factory = sessionmaker(bind=engine)
    with factory() as db:
        db.add_all(
            [
                Question(
                    id="q-photo",
                    chapter_id="chp-test",
                    number=1,
                    kind="recall",
                    prompt="What is photosynthesis?",
                    expected_answer=ANSWER,
                    recall_chunks=[],
                    key_points=list(KEY_POINTS),
                    traps=[],
                    required_words=None,
                ),
                Question(
                    id="q-empty",
                    chapter_id="chp-test",
                    number=2,
                    kind="recall",
                    prompt="What is glucose?",
                    expected_answer="Glucose is made by plants.",
                    recall_chunks=[],
                    key_points=["glucose"],
                    traps=[],
                    required_words=[],
                ),
                Question(
                    id="q-compare",
                    chapter_id="chp-test",
                    number=3,
                    kind="compare",
                    prompt="Compare A and B?",
                    expected_answer="A is one. B is two.",
                    recall_chunks=[],
                    key_points=[],
                    traps=[],
                    required_words=None,
                ),
                Question(
                    id="q-stored",
                    chapter_id="chp-test",
                    number=4,
                    kind="recall",
                    prompt="Kept?",
                    expected_answer=ANSWER,
                    recall_chunks=[],
                    key_points=list(KEY_POINTS),
                    traps=[],
                    required_words=["kept"],
                ),
            ]
        )
        db.commit()

    dry = backfill.run_backfill(apply=False, session_factory=factory)
    assert dry["targets"] == 2
    assert dry["skipped_compare"] == 1
    assert dry["applied"] == 0
    assert dry["dry_run"] is True
    assert dry["photo_question"] == "q-photo"
    assert "green" in dry["photo_bag"]
    assert "carbon dioxide" in dry["photo_bag"]

    applied = backfill.run_backfill(apply=True, session_factory=factory)
    assert applied["applied"] == 2

    with factory() as db:
        photo = db.get(Question, "q-photo")
        assert "green" in photo.required_words
        assert "carbon dioxide" in photo.required_words
        assert db.get(Question, "q-compare").required_words is None
        assert db.get(Question, "q-stored").required_words == ["kept"]

    again = backfill.run_backfill(apply=True, session_factory=factory)
    assert again["targets"] == 0
    assert again["applied"] == 0


def test_backfill_refresh_recomputes_drops_and_fills(tmp_path):
    backfill = _load_backfill_module()
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'refresh.db'}")
    Subject.__table__.create(engine)
    Chapter.__table__.create(engine)
    Question.__table__.create(engine)
    factory = sessionmaker(bind=engine)
    clean_bag = merge_required_words(
        ANSWER, KEY_POINTS, ["carbon dioxide", "green plants"], "en"
    )
    with factory() as db:
        db.add(
            Subject(
                id="sub-test",
                name="Science",
                code="science-test",
                class_level="Class 7",
                is_language=False,
                configurable=True,
                sort_order=0,
            )
        )
        db.add(
            Chapter(
                id="chp-test",
                subject_id="sub-test",
                class_level="Class 7",
                title="Plants",
                summary="",
                language="en",
                sort_order=0,
            )
        )
        db.add_all(
            [
                Question(
                    id="q-refresh",
                    chapter_id="chp-test",
                    number=1,
                    kind="recall",
                    prompt="What is photosynthesis?",
                    expected_answer=ANSWER,
                    recall_chunks=[],
                    key_points=list(KEY_POINTS),
                    traps=[],
                    required_words=["carbon dioxide", "quantum flux", "green plants"],
                ),
                Question(
                    id="q-null",
                    chapter_id="chp-test",
                    number=2,
                    kind="recall",
                    prompt="What is photosynthesis?",
                    expected_answer=ANSWER,
                    recall_chunks=[],
                    key_points=list(KEY_POINTS),
                    traps=[],
                    required_words=None,
                ),
                Question(
                    id="q-compare",
                    chapter_id="chp-test",
                    number=3,
                    kind="compare",
                    prompt="Compare A and B?",
                    expected_answer="A is one. B is two.",
                    recall_chunks=[],
                    key_points=[],
                    traps=[],
                    required_words=["stale"],
                ),
                Question(
                    id="q-clean",
                    chapter_id="chp-test",
                    number=4,
                    kind="recall",
                    prompt="What is photosynthesis?",
                    expected_answer=ANSWER,
                    recall_chunks=[],
                    key_points=list(KEY_POINTS),
                    traps=[],
                    required_words=list(clean_bag),
                ),
            ]
        )
        db.commit()

    dry = backfill.run_backfill(apply=False, refresh=True, session_factory=factory)
    assert dry["refreshed"] == 3
    assert dry["applied"] == 0
    assert dry["dry_run"] is True
    with factory() as db:
        assert "quantum flux" in db.get(Question, "q-refresh").required_words

    applied = backfill.run_backfill(apply=True, refresh=True, session_factory=factory)
    assert applied["refreshed"] == 3
    assert applied["applied"] == 3

    with factory() as db:
        refreshed = db.get(Question, "q-refresh").required_words
        assert "quantum flux" not in refreshed
        assert "carbon dioxide" in refreshed
        assert "green plants" in refreshed
        assert "green" in db.get(Question, "q-null").required_words
        assert db.get(Question, "q-compare").required_words is None
        assert db.get(Question, "q-clean").required_words == clean_bag

    again = backfill.run_backfill(apply=True, refresh=True, session_factory=factory)
    assert again["refreshed"] == 0
    assert again["applied"] == 0


def test_f5_stall_ending_on_the_after_anchor_does_not_fire():
    # The child stopped exactly at "plants": they have not passed the
    # missing "green" slot, so this is a stall, not a faithful recitation.
    result = detect_slot_correction(
        _question(),
        "Photosynthesis is the process where plants",
        language="en",
    )
    assert result is None


def test_f5_counterpart_past_the_after_anchor_still_fires_green():
    result = detect_slot_correction(
        _question(),
        "Photosynthesis is the process where plants use",
        language="en",
    )
    assert result is not None
    assert result.bag_token == "green"
    assert result.line == "the process in which green plants use"


def test_f5_paraphrase_tail_still_fires_carbon_dioxide():
    # Section 11.viii characterisation: the first firing gap precedes the
    # paraphrased ending ("prepare glucose and give out oxygen").
    result = detect_slot_correction(
        _question(),
        "Plants use sunlight and water to prepare glucose and give out oxygen",
        language="en",
    )
    assert result is not None
    assert result.bag_token == "carbon dioxide"
    assert result.line == "sunlight, carbon dioxide and water to make"
