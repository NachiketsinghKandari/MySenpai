"""One profile per language; every table derives from it."""

from __future__ import annotations

from types import SimpleNamespace

from app.settings import VOICE_LANGUAGES, Settings
from app.voice import voice_catalog
from app.tutor.language import LANGUAGES, copy_for, profile_for
from app.tutor.pedagogy.question_content import prompt_text
from app.tutor.pedagogy.recast import finish_line


def test_every_routable_language_has_a_profile():
    assert set(LANGUAGES) == set(VOICE_LANGUAGES)
    assert profile_for("not-a-language").code == "en"


def test_every_profile_resolves_voice_copy_and_punctuation():
    settings = Settings(_env_file=None)
    for code, profile in LANGUAGES.items():
        assert profile.code == code
        assert profile.tts_voice and profile.tts_code
        assert profile.stt_sarvam and profile.stt_deepgram
        assert profile.align_code
        assert profile.prompt_field
        assert copy_for(code) is profile.copy
        assert copy_for(code)["stop"]
        assert voice_catalog.voice_for(code) == profile.tts_voice
        assert voice_catalog.language_code_for(code) == profile.tts_code
        expected_pace = (
            settings.sarvam_tts_pace_indic
            if profile.indic
            else settings.sarvam_tts_pace
        )
        assert voice_catalog.pace_for(code, settings) == expected_pace
        assert (code in voice_catalog.INDIC_LANGUAGES) is profile.indic


def test_prompt_reads_the_profile_fields():
    question = SimpleNamespace(
        prompt="Canonical prompt",
        prompt_en="English prompt",
        prompt_hi="हिंदी",
        prompt_hinglish="Hinglish",
        prompt_mr="मराठी",
    )
    for code, profile in LANGUAGES.items():
        assert prompt_text(question, code) == getattr(question, profile.prompt_field)


def test_finish_line_uses_the_profile_terminal():
    assert finish_line("releases oxygen", "mr").endswith("।")
    assert finish_line("releases oxygen", "hi").endswith("।")
    assert finish_line("releases oxygen", "en").endswith(".")
    assert finish_line("releases oxygen", "hinglish").endswith(".")


def test_every_profile_has_the_same_copy_keys():
    expected = {
        "model_chunk",
        "needs_practice",
        "complete",
        "stop",
        "try_again",
        "next_question",
        "not_right_answer",
        "still_there",
    }
    for code, profile in LANGUAGES.items():
        assert set(profile.copy) == expected, code
        assert all(value.strip() for value in profile.copy.values()), code
    assert len({profile.prompt_field for profile in LANGUAGES.values()}) == len(LANGUAGES)


def test_marathi_copy_uses_danda_not_period_terminal():
    for key, value in LANGUAGES["mr"].copy.items():
        assert not value.endswith("."), key


def test_dangling_glue_includes_added_tokens():
    assert {"तक", "लिए", "बिना", "द्वारा"} <= LANGUAGES["hi"].dangling_glue
    assert {"कडे", "साठी", "शिवाय"} <= LANGUAGES["mr"].dangling_glue
    assert {"jo", "evam", "tatha"} <= LANGUAGES["hinglish"].dangling_glue
