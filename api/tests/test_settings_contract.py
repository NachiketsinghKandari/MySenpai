"""Configuration contracts that the old suite only covered with both keys
present or both absent.

The deployment table in the README promises `auto` per provider; these tests
pin the partial-key cases and the forced-TTS failure.

``.env.example`` must not drift from the ``Settings`` defaults either: the
example file is what a fresh clone copies to ``.env``, so a stale value there
silently overrides the code default. Documented (commented or active) knobs
are parsed the same way, so comments cannot hide a wrong value.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.settings import Settings, VoiceConfigError
from factories import settings as _settings

ENV_EXAMPLE = Path(__file__).resolve().parents[1] / ".env.example"

FIXED_KEYS = (
    "STT_PREROLL_MS",
    "STT_TAIL_MS",
    "R2_BUCKET",
    "SEED_DEMO",
    "LLM_PROMPT_FRAGMENTS_ENABLED",
    "ENRICHMENT_ENABLED",
    "ENRICHMENT_TIMEOUT_S",
)

DOCUMENTED_PREFIXES = (
    "CONTINUATION_",
    "SLOT_CORRECTION_",
    "TTS_ALIGNMENT_",
    "TTS_PROVIDER_",
)

EXPECTED_DOCUMENTED = {
    "CONTINUATION_OVERLAP_TOKENS",
    "CONTINUATION_NEW_TOKENS",
    "CONTINUATION_MAX_NEW_TOKENS",
    "SLOT_CORRECTION_ENABLED",
    "SLOT_CORRECTION_SHADOW",
    "SLOT_CORRECTION_DELAY_S",
    "SLOT_CORRECTION_MAX_BUDGET_USED",
    "TTS_ALIGNMENT_ENABLED",
    "TTS_ALIGNMENT_MIN_RATIO",
    "TTS_ALIGNMENT_CONCURRENCY",
    "TTS_PROVIDER_EN",
    "TTS_PROVIDER_HI",
    "TTS_PROVIDER_HINGLISH",
    "TTS_PROVIDER_MR",
}


def test_the_test_environment_does_not_read_the_developer_dotenv():
    """A test run must not use production keys, VAD or LLM settings."""
    from app.settings import get_settings

    settings = get_settings()
    assert settings.app_env == "test"
    assert settings.llm_ready is False
    assert not settings.sarvam_api_key
    assert not settings.deepgram_api_key


def test_auto_with_only_deepgram_still_listens_to_indic():
    settings = _settings(deepgram_api_key="deepgram-test", sarvam_api_key=None)
    for language in ("en", "hi", "hinglish", "mr"):
        assert settings.resolve_stt_provider(language) == "deepgram"
    # No Sarvam key means no Sarvam voice.
    assert settings.resolve_tts_provider() == "browser"


def test_auto_with_only_sarvam_still_listens_to_english():
    settings = _settings(sarvam_api_key="sarvam-test", deepgram_api_key=None)
    for language in ("en", "hi", "hinglish", "mr"):
        assert settings.resolve_stt_provider(language) == "sarvam"
    assert settings.resolve_tts_provider() == "sarvam"


def test_forced_tts_without_a_key_fails_loudly():
    settings = _settings(tts_provider="sarvam", sarvam_api_key=None)
    with pytest.raises(VoiceConfigError, match="SARVAM_API_KEY"):
        settings.resolve_tts_provider()


def test_a_bad_per_language_override_names_its_variable():
    settings = _settings(stt_provider_hi="whisper")
    with pytest.raises(VoiceConfigError, match="STT_PROVIDER_HI"):
        settings.resolve_stt_provider("hi")


def _parse_env_example() -> dict[str, str]:
    parsed: dict[str, str] = {}
    for raw_line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("#"):
            line = line[1:].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or not key.replace("_", "").isalnum():
            continue
        value = value.strip().split(" #", 1)[0].strip().strip("'\"")
        parsed[key] = value
    return parsed


def _matches_default(env_value: str, default: object) -> bool:
    if default is None:
        return env_value == ""
    if isinstance(default, bool):
        return env_value.lower() in {"true", "1", "yes", "on"} and default or (
            env_value.lower() in {"false", "0", "no", "off"} and not default
        )
    if isinstance(default, int):
        try:
            return int(env_value) == default
        except ValueError:
            return False
    if isinstance(default, float):
        try:
            return float(env_value) == default
        except ValueError:
            return False
    return env_value == str(default)


def _field_default(env_name: str) -> object:
    return Settings.model_fields[env_name.lower()].default


def test_env_example_fixed_values_match_settings_defaults():
    parsed = _parse_env_example()
    for key in FIXED_KEYS:
        assert key in parsed, key
        assert _matches_default(parsed[key], _field_default(key)), key


def test_documented_knobs_are_real_settings_fields():
    parsed = _parse_env_example()
    documented = {
        key for key in parsed if key.startswith(DOCUMENTED_PREFIXES)
    }
    assert EXPECTED_DOCUMENTED <= documented
    for key in sorted(documented):
        field = key.lower()
        assert field in Settings.model_fields, key
        assert _matches_default(parsed[key], _field_default(key)), key
