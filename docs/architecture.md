# Architecture: the voice tutor

One student, one tutor, one pause rule, one language registry. Everything else
is an adapter around that.

## Pipeline

```
browser mic (AEC on)
  → FastAPI websocket transport         api/app/routers/live_tutor_ws.py
  → VAD (Silero)                        api/app/voice/voice_activity.py
  → speech gate (drop silence + echo)   api/app/voice/speech_gate.py
  → STT (Deepgram or Sarvam)            api/app/providers/{deepgram,sarvam}/streaming_stt.py
  → TutorProcessor                      api/app/tutor/engine/tutor_processor.py
      ├─ SessionWriter (DB shell)       api/app/tutor/session/session_writer.py
      ├─ grading.evaluate_answer        api/app/tutor/pedagogy/grading.py
      ├─ coaching ladder              api/app/tutor/pedagogy/coaching.py
      ├─ continuation span            api/app/tutor/pedagogy/continuation.py
      └─ lesson policy / completion     api/app/tutor/pedagogy/lesson_policy.py
  → CachedSpeechMixin (L1 PCM cache)    api/app/voice/cached_speech.py
  → WebSocketTTSSink → browser          api/app/tutor/engine/tutor_processor.py
```

Finalizing a session does two writes under one claim: XP and the spaced-review
schedule (`tutor/pedagogy/review_state.py` applies one schedule row per
practised question). A review session is the other session kind
(`routers/review.py`): it snapshots the due questions across chapters, reports
itself as the synthesized "Mixed review" card, and runs the same pipeline.

There is one socket, `/ws/pipecat/sessions/{session_id}`. The keyless fallback
runs through the same route: browser speech recognition sends `transcript`
frames, and a browser TTS provider sends the line as text for
`speechSynthesis` instead of starting a media service. The legacy
`/ws/sessions` runner is deleted.

## Package map

| Package | Owns |
|---|---|
| `app/tutor/` | the turn engine, pedagogy, session persistence, language profiles, text helpers |
| `app/providers/` | one package per vendor (`sarvam/`, `deepgram/`) plus the adapter contracts and registry |
| `app/voice/` | word marks/timing, speech text, VAD, gate, recorder, catalog, clip assets, L1 cache |
| `app/core/` | authorization and the session cost ledger |
| `app/platform/` | the LLM client and object storage |
| `app/content/` | chapter material ingestion |
| `app/routers/` | HTTP and websocket transport |

## Naming

A file name is the subject plus its role, not a generic noun. The pattern is
consistent enough to find a module without opening it:

| Role | Names |
|---|---|
| data / schema | `word_marks.py`, `word_timing.py`, `api_schemas.py`, `database_models.py`, `control_frames.py` |
| persistence | `database.py`, `session_writer.py`, `session_cost.py`, `object_storage.py` |
| provider adapter | `streaming_stt.py`, `streaming_tts.py`, `rest_tts.py`, `readback_tts.py`, `word_alignment.py` |
| policy / pure logic | `grading.py`, `coaching.py`, `lesson_policy.py`, `question_content.py`, `recast.py`, `review_state.py` |
| transport | `live_tutor_ws.py`, `voice_readback.py`, `chapter_catalog.py`, `review.py`; `ws_admission.py` for the shared socket gate |

## Adapter contracts

`providers/contracts.py` is the boundary. It defines the request objects, the
builder aliases and the one `ProviderError` base:

- `LiveSttBuilder` and `LiveTtsBuilder` return a Pipecat `FrameProcessor`.
- `ReadbackVoice` is a one-shot adapter: `media_type`, `cacheable`,
  `synthesize(text, language)` and `stream(text, language)`.
- `SarvamError` and `DeepgramTTSError` inherit `ProviderError`, so the router
  maps construction and synthesis failures without naming a vendor.

`providers/registry.py` is the only place that maps a configured name to a
class:

```python
LIVE_STT = {"sarvam": build_sarvam_stt, "deepgram": build_deepgram_stt}
LIVE_TTS = {"sarvam": build_sarvam_tts}
READBACK_TTS = {"sarvam": SarvamTTS, "deepgram": DeepgramTTS}
```

The live router calls `build_live_stt` / `build_live_tts`; the read-back route
calls `build_readback_tts`. Neither imports a vendor module. `media_type` and
`cacheable` let the read-back route share one response path without branching
on `"sarvam"` or `"deepgram"`.

## How to extend

**A provider.** Add `providers/<vendor>/streaming_stt.py` (or
`streaming_tts.py` / `readback_tts.py`) exporting a builder or an adapter that
satisfies `providers/contracts.py`. Register it in `providers/registry.py` and
add the name to `settings.STT_CHOICES` / `TTS_CHOICES` if it should be
selectable. No router change.

**A language.** Add `tutor/language/<code>.py` exporting one `LanguageProfile`
(code, voice/code/pace, Sarvam and Deepgram STT codes, STT mode, align code,
read-back voice, prompt/hint fields, terminal, conjunction, copy). Add it to
the `_PROFILES` tuple in `tutor/language/registry.py`. Every provider map,
`VOICE_LANGUAGES` and the voice catalog update automatically; the existing
language tests iterate the registry.

**A pedagogy rule.** Add a pure module under `tutor/pedagogy/` and export it
from `tutor/pedagogy/__init__.py`; the engine only orchestrates it. Do not
import the engine, DB session, or a provider from a pedagogy module.

## Where a decision lives

- **Grading** is pure and lives in `grading.evaluate_answer`. It matches each
  point exactly on content words, then returns landed/missing labels, the
  coaching line, and the completion plan. The plan measures coverage on the
  authored points: none missing is a clean close, half or fewer missing gets
  the model answer once, and more than half missing becomes the read-along.
- **The ladder and the continuation** are pure. The ladder lives in
  `coaching.py`; the continuation lives in `continuation.py`.
  `continuation_span(question, heard)` is the only place a stall inside the
  model answer becomes words; it returns token indices, not a re-tokenised
  string. A missing point is spoken as the authored model sentence that
  carries it, never as a bare label; the terminal rung is the full model
  answer.
- **Turn-taking** is `TutorProcessor`: VAD, the one pause deadline, echo
  suppression, barge-in, reveal ordering and the DB hand-off. It owns timers,
  not wording.
- **Persistence** is `SessionWriter`: buffered turns/observations, one commit
  at a question boundary.

## One pause, one decision

Both providers end a turn at **2.0 s from the actual speech end**
(`deepgram_endpointing_ms`, `deepgram_turn_silence_s`, `sarvam_stt_silence_ms`).
Deepgram's `speech_final` is the provider's decision. If it arrives while the
local VAD still hears the child, it is held and committed at the VAD stop
instead of charging a second full silence window. A bare segment final is
accumulated, not graded.

The local timer is a backstop. It waits 2.0 s from speech end, then holds for
`stt_final_grace_s` (0.5 s) so the provider's complete final can land before a
phrase-boundary prefix is graded. The grace applies even after a held
`speech_final`, because the provider can finalise a truncated segment and send
the tail separately. At the deadline `_decide_pending` makes one
choice:

- the fragment continues the model answer → say the next few words and keep the
  turn open;
- otherwise → grade.

A pause nudge is spoken as soon as that decision lands
(`pause_nudge_delay_s` defaults to 0.0). With the VAD's 0.3 s stop tail, the
decision lands about 2.2 s after the stop frame, and TTS adds roughly 0.2-0.3 s
to the first audible word. If the child resumes, the scheduled nudge is
cancelled. A thinking pause is never graded as a turn.

## One language registry

`api/app/tutor/language/` holds one frozen `LanguageProfile` per routable
language (`VOICE_LANGUAGES`, derived from the registry). It is data, not a
subclass:

| Field | Example (`mr`) |
|---|---|
| `tts_voice`, `tts_code`, `indic` | `ishita_mr_conversational`, `mr-IN`, `True` |
| `stt_sarvam`, `stt_deepgram` | `mr-IN`, `mr` |
| `stt_mode` | `transcribe` (`codemix` for Hinglish) |
| `align_code` | `mr` (`multi` for the en-hi companion voice) |
| `readback_provider`, `readback_voice` | `sarvam`, `flux-pooja-mr` |
| `prompt_field`, `hint_field` | `prompt_mr`, `hint_mr` |
| `terminal` | `।` (`.` for Roman-script languages) |
| `conjunction` | `आणि` (`and` in English) |
| `copy` | authored `greet`, `complete`, `stop`, `next_question`, … |

`voice/voice_catalog.py`, the live STT maps, the aligner, the Deepgram
read-back voices, the one-shot read-back route, `pedagogy/question_content.py`
and `pedagogy/recast.py` all derive from this registry, so a voice and its
cache key cannot disagree. Only two branches remain language-shaped: which
authored prompt/hint field is read, and the terminal mark. If a language later
needs different *logic* (morphology, a different LLM policy), add a strategy to
the profile; do not subclass the tutor.

## Stored speech

The compiler stores one WAV per static line (prompt, hint, model answer, each
point, verdicts, compiled follow-ups), addressed by text + voice + pace, with
canonical word marks (`stt-nova3-v1` when the Deepgram alignment pass succeeds,
`envelope-v1` otherwise). The live cache keeps the decoded PCM in L1.

Storage has three tiers. R2 is canonical. `AutoObjectStorage` mirrors `tts/`
objects to local disk and reads local first, so a warm process avoids an R2
round trip; `STORAGE_CACHE_MAX_MB` caps that cache and the oldest clips are
pruned. The process memory cache is the third tier. Recordings and uploads are
not mirrored: they are one-shot and would only fill the disk.

The compiler stores both a point and its finished sentence form (`food` and
`Food.`), because a correction finishes the point at runtime and the cache key
is exact after whitespace normalization.

A continuation is **not** a new line. `TutorProcessor` slices the already-warm
answer clip from the first echoed word's `start_ms` to the last continuation
word's `end_ms`, and `CachedSpeechMixin.play_clip` queues that PCM directly.
The two counts use different units on purpose: the echo is
`CONTINUATION_OVERLAP_TOKENS = 3` surface tokens, while the new part is
`CONTINUATION_CONTENT_WORDS = 2` meaningful words with glue included. Two
*tokens* would end on "in which"; two *content words* give "in which green
plants". The content-word test is a local lookup table, not a model call; the
pause path stays instant and offline. A sliced
line is recorded in `_said_lines`, so a delayed final cannot re-speak it through
live TTS; a graded continuation takes the same slice path. A missing clip,
envelope-only marks, or a token mismatch falls back to ordinary synthesis.

## Logging

Modules use `logging.getLogger(__name__)`. `main.py` configures the root level
once and raises the `app` namespace to `settings.log_level`. There is no
`app/logging.py`: CLI scripts run as `python app/<script>.py`, which puts
`app/` on `sys.path`, where a module named `logging` would shadow the stdlib.
`prewarm_audio.py` and `backfill_word_marks.py` configure their own root level
because they run outside the API process.

## Shared units

One value, one owner:

| Value | Owner |
|---|---|
| frontend language codes, labels, locales | `app/src/lib/languages.ts` |
| API error message coercion | `app/src/lib/errors.ts` |
| class levels and default | `app/src/lib/classes.ts` |
| browser storage keys and cross-module events | `app/src/lib/storageKeys.ts` |
| TTS character limit | `providers/contracts.MAX_TTS_CHARS` |
| the reserved review chapter id on the wire | `tutor/pedagogy/review_state.REVIEW_CHAPTER_ID`, mirrored in `app/src/lib/api/types.ts` |
| language copy keys | `tutor/language/*.py`, guarded by one test |
| legacy browser STT language/mode | `SarvamSTT.for_language` |

The frontend language list mirrors the backend registry. `sharedUnits.test.ts`
checks the four supported codes and rejects an unsupported value like `kn`.
That test is the guard; do not add a second language list in a page.

Deliberately still split, because moving them is a migration rather than a
rename:

- authored prompt/hint columns (`prompt_hi`, `hint_mr`, …) still need one
  column per language; a keyed locale map is the future shape.
- provider overrides are still individual settings fields.
- CSS still carries legacy values beside the `--lamp-*` roles.
- page loading/empty/error shells and avatars still have local copies; extract
  them with a screenshot review, not as a blind codemod.

## Comments

Module docstrings say what the file owns and the invariant it protects.
Inline comments explain only non-obvious constraints (ordering, echo, cache or
money); the long rationale belongs here. When behaviour changes, update this
file and `docs/plan-pipeline-simplification.md`, not a comment thread.

## Clarity budget

The product source follows the ECC `coding-standards` floor: 200-400 lines is
typical for a file, 800 is the hard ceiling, and a function stays under 60
lines. Six pre-existing voice files and the recitation page predate that floor.
They are frozen in `scripts/code_clarity_baseline.json` rather than rewritten
in one pass.

`scripts/check_code_clarity.py` is a ratchet. A baselined file or function may
shrink but never grow; a new file or function over budget fails. CI runs it as
the `clarity` job. After a shrink, run:

```bash
python scripts/check_code_clarity.py --update-baseline
```

That records the smaller number. Do not raise a baseline to make room for new
code; split the file or extract the function instead.

## Migration transaction rules

A batch rebuild (migration 0012 rebuilds `learning_sessions`) drops the
original table, which SQLite rejects with foreign-key enforcement on while
child rows reference it. SQLite ignores `PRAGMA foreign_keys` changes inside
a transaction once one has begun, and pysqlite only begins lazily, so
toggling from inside a migration is unreliable: it is a no-op after earlier
DML in the same run, and re-enabling in-transaction leaves the pooled
connection with FKs off. `api/migrations/env.py` therefore toggles FKs off
before Alembic's transaction and back on afterwards, on local SQLite and
the Turso HTTP dialect alike (both report dialect name `sqlite`; the Turso
pragma is per-connection and honours the toggle on the migration
connection, verified against the live database 2026-12-13). Migrations
that rebuild a referenced table also drop any stale `_alembic_tmp_<table>`
leftover from an interrupted attempt first — batch mode cannot create its
scratch table twice — and verify with `PRAGMA foreign_key_check` before
committing.

## What is deliberately not here

- No device-side clip cache: "preloaded" means compiled on the server and warm
  in the server's L1.
- No per-language tutor subclass. The state machine is one implementation.
- No second voice runtime. `/ws/pipecat/sessions` is the only socket; keyless
  browser providers are a text-only fallback inside it, not a separate tutor.
