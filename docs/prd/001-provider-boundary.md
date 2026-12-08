# PRD 001 — Consolidate the Sarvam provider boundary

> Historical record. The tree moved in December 2026: provider modules now live
> under `api/app/providers/<vendor>/`, not `api/app/services/`. The decisions
> and the two-client finding below still stand; read paths accordingly.

**Status:** ready for implementation  
**Branch:** `feat/voice-cost-pipeline`  
**Date:** 2026-12-07  
**Related audit:** `docs/research/local/project-structure-audit.md`

## 1. Problem

The backend already has one module per provider under `api/app/services/`, but
the Sarvam boundary leaks in four ways:

| # | Defect | Evidence | Consequence |
|---|---|---|---|
| A1 | Two Sarvam TTS clients with different policy | `services/sarvam.py:143-192` (mp3, 22.05 kHz, 30 s, no retry) vs `services/tts_assets.py:222-255` (wav, 24 kHz, 60 s, 3 retries) | A codec, timeout, or retry fix lands in one path and silently skips the other. |
| A2 | Voice/language/pace maps duplicated | `SarvamTTS.speaker_for/language_code_for/pace_for`; `config.sarvam_pace_for`; `voice_catalog.py` already owns all three | Two sources of truth for which voice reads a line, and at what pace. |
| A3 | Pipecat Sarvam subclasses live in a router | `routers/pipecat_ws.py:52-90` | The router owns transport recovery and cache composition, not just routing. |
| A4 | `resolve_tts_provider()` has no language | `config.py:322-326`; contrast `resolve_stt_provider(language)` at `:328` | Per-language TTS routing (Sarvam for Marathi, Google/Azure for English/Hindi) cannot be configured. |

This is not a request for a `providers/` package. The structure audit found that
a full move would touch 1,073 lines across 5 files and 26 files of imports for
no behavioural gain, invert layering, and lose the STT/TTS modality in the
current class names. Do the narrow version below.

## 2. Goals

1. **One Sarvam TTS request path.** Live and build differ only by an explicit
   `TTSFormat` policy, never by a second copy of the HTTP call.
2. **One voice/language/pace map.** `services/voice_catalog.py` is the only
   place a voice, language code, or pace is chosen.
3. **Move the Pipecat Sarvam services** out of the router into
   `services/pipecat_sarvam.py`.
4. **Make TTS provider selection language-aware**, with per-language overrides,
   without changing today's defaults.
5. Keep the current behaviour and the 489-test baseline green.

## 3. Non-goals

- No `providers/` package and no folder-wide rename.
- No Google/Azure TTS implementation; this PRD adds the seam, not the adapters.
- No change to the readback policy in `routers/voice.py` (English readback stays
  on Deepgram, Indic readback stays on Sarvam).
- No database migration, no UI change, no prompt/content change.

## 4. Design

### 4.1 One Sarvam TTS request path

Add to `api/app/services/sarvam.py`:

```python
@dataclass(frozen=True)
class TTSFormat:
    codec: str
    sample_rate: int
    timeout_s: float
    retries: int = 0
    backoff_s: float = 0.0
    media_type: str = "audio/mpeg"

LIVE_TTS = TTSFormat("mp3", 22_050, 30.0, 0, 0.0, "audio/mpeg")
BUILD_TTS = TTSFormat("wav", 24_000, 60.0, 3, 1.5, "audio/wav")
```

`SarvamTTS.synthesize(text, language="en", *, format=LIVE_TTS)` becomes the
only place that builds the Sarvam payload and posts to `TTS_URL`.

- `output_audio_codec=format.codec`
- `speech_sample_rate=format.sample_rate`
- `timeout=format.timeout_s`
- retries only on `429` and `5xx`, up to `format.retries + 1` attempts
- sleep `format.backoff_s * (attempt + 1)` between attempts
- return `(audio_bytes, format.media_type)`

`services/tts_assets.synthesize_wav` becomes a thin compatibility wrapper:

```python
async def synthesize_wav(text: str, language: str, settings: Settings) -> bytes:
    audio, _ = await SarvamTTS(settings).synthesize(text, language, format=BUILD_TTS)
    return audio
```

Remove the now-unused `httpx`, `base64`, and `TTS_URL` imports from
`tts_assets.py`. Keep `synthesize_wav` importable: tests and any callers
monkeypatch it.

### 4.2 One voice/language/pace map

`services/voice_catalog.py` remains the single source:

- `voice_for(language, fallback)`
- `language_code_for(language, fallback)`
- `pace_for(language, settings)`

`SarvamTTS.speaker_for`, `language_code_for`, and `pace_for` become one-line
delegates to those functions, or are removed if no caller remains. Remove
`Settings.sarvam_pace_for`; update `routers/pipecat_ws.py:287` to call
`voice_catalog.pace_for(language, settings)`.

All call sites that currently index `TTS_VOICES[language]` or
`TTS_LANGUAGES[language]` directly must use the functions so a missing language
gets the documented fallback instead of a `KeyError`.

### 4.3 Extract Pipecat Sarvam services

Create `api/app/services/pipecat_sarvam.py` and move:

- `RecoveringSarvamTTSService` (`routers/pipecat_ws.py:52`)
- `CachedSarvamTTSService` (`:85`)

`routers/pipecat_ws.py` imports `CachedSarvamTTSService` from the new module.
Update tests that import the classes from the router. Do not leave a re-export;
the audit wants the service to have one home.

No behaviour change: the recovery logic, queue, and cache mixin are moved
verbatim.

### 4.4 Language-aware TTS selection

Add optional per-language settings:

```python
tts_provider_en: str | None = None
tts_provider_hi: str | None = None
tts_provider_hinglish: str | None = None
tts_provider_mr: str | None = None
```

`Settings.resolve_tts_provider(language: str = "en")` precedence:

1. `TTS_PROVIDER_<LANG>` if set and not `auto`
2. `TTS_PROVIDER` if not `auto`
3. `auto`: `sarvam` when `SARVAM_API_KEY` is present, else `browser`

This preserves today's default. A deployment can now set
`TTS_PROVIDER_MR=google` (once the adapter exists) without changing English or
Hindi.

Update call sites:

- `routers/ws.py:85` passes `session.language`
- `Settings.resolve_voice_providers(language)` passes the language
- `Settings.voice_config_errors()` checks every `VOICE_LANGUAGES` entry for TTS
  overrides, mirroring the STT loop
- `Settings.health_payload()` uses `resolve_tts_provider()` with the default
  language, or reports the per-language map if it already loops

Do **not** collapse `readback_provider()` into this function yet. The readback
path deliberately sends English to Deepgram and Indic to Sarvam; that is a
separate product policy. It may consult an explicit per-language override, but
its `auto` behaviour must not change.

## 5. Acceptance criteria

- `rg "output_audio_codec" api/app` finds exactly one site: `sarvam.py`.
- `rg "httpx.AsyncClient" api/app/services/tts_assets.py` returns nothing.
- `rg "class .*SarvamTTSService" api/app/routers` returns nothing.
- `rg "TTS_VOICES\[|TTS_LANGUAGES\[" api/app` returns only
  `services/voice_catalog.py`.
- `SarvamTTS.synthesize` preserves the live defaults exactly: mp3, 22050,
  30 s, no retry, `enable_preprocessing=True`.
- Build path preserves wav, 24000, 60 s, 3 retries, 1.5 s linear backoff.
- `resolve_tts_provider("en")` with no override and a Sarvam key returns
  `"sarvam"`; with no key returns `"browser"`; `TTS_PROVIDER_MR` wins over the
  global choice.
- Full API suite and Vite build green; no behaviour change on the normal path.

## 6. Test plan

New `api/tests/test_sarvam_contract.py`:

- `test_live_payload_is_mp3_22050_30s_no_retry`
- `test_build_payload_is_wav_24000_60s`
- `test_build_retries_429_then_succeeds`
- `test_build_retries_5xx_then_succeeds`
- `test_live_does_not_retry_429`
- `test_live_and_build_choose_same_voice_language_pace`

New/extended `api/tests/test_providers.py`:

- `test_tts_language_override_beats_global`
- `test_tts_global_forced_provider_beats_auto`
- `test_tts_auto_without_key_is_browser`
- `test_tts_override_with_missing_key_raises`
- `test_readback_policy_unchanged`

`api/tests/test_live_tutor_ws_contract.py`:

- update imports to `app.services.pipecat_sarvam`
- `test_pipecat_sarvam_classes_are_not_defined_in_router` (inspect the module)

Add a contract fixture that builds the same `(text, language)` through the live
and build policies and asserts identical voice, language code, and pace.

## 7. Why the suite missed it

Existing tests mock `SarvamTTS.synthesize` and `tts_assets.synthesize_wav`
separately, so they never assert that the two clients share an identity or a
retry policy. Provider-selection tests call `resolve_tts_provider()` without a
language because the signature has no language. The Pipecat subclasses are
covered only by integration tests that import the router, so a test can pass
without noticing where the class lives.

The full analysis is in `docs/research/local/test-gap-analysis.md`.

## 8. Risks and rollout

- **Risk:** callers depend on `SarvamTTS.speaker_for` / `pace_for`. Keep them as
  delegates for one release; remove only after `rg` shows no callers.
- **Risk:** `resolve_tts_provider()` is used by health and the legacy socket.
  Default behaviour is unchanged; only explicit per-language env vars change
  routing.
- **Risk:** import churn from the service extraction. No logic moves; run the
  full suite.
- **Rollout:** one commit, no migration, no feature flag. The new settings are
  inert until set.
