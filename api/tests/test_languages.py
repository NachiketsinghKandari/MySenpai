"""One profile per language; every table derives from it."""

from __future__ import annotations

from types import SimpleNamespace

from app.settings import VOICE_LANGUAGES, Settings
from app.voice import voice_catalog
from app.tutor.language import LANGUAGES, copy_for, profile_for
from app.tutor.pedagogy.question_content import hint_text, prompt_text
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
        assert profile.prompt_field and profile.hint_field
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


def test_prompt_and_hint_read_the_profile_fields():
    question = SimpleNamespace(
        prompt="English prompt",
        prompt_hi="हिंदी",
        prompt_hinglish="Hinglish",
        prompt_mr="मराठी",
        hint="English hint",
        hint_hi="संकेत",
        hint_hinglish="Ishara",
        hint_mr="सूचना",
    )
    for code, profile in LANGUAGES.items():
        assert prompt_text(question, code) == getattr(question, profile.prompt_field)
        assert hint_text(question, code) == getattr(question, profile.hint_field)


def test_finish_line_uses_the_profile_terminal():
    assert finish_line("releases oxygen", "mr").endswith("।")
    assert finish_line("releases oxygen", "hi").endswith("।")
    assert finish_line("releases oxygen", "en").endswith(".")
    assert finish_line("releases oxygen", "hinglish").endswith(".")


def test_every_profile_has_the_same_copy_keys():
    expected = set(LANGUAGES["en"].copy)
    for code, profile in LANGUAGES.items():
        assert set(profile.copy) == expected, code
        assert all(value.strip() for value in profile.copy.values()), code
    assert len({profile.prompt_field for profile in LANGUAGES.values()}) == len(LANGUAGES)
    assert len({profile.hint_field for profile in LANGUAGES.values()}) == len(LANGUAGES)
