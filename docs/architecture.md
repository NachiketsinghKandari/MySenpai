# Architecture: the voice tutor

One student, one tutor, one pause rule, one language registry. Everything else
is an adapter around that.

```
browser mic (AEC on)
  → FastAPI websocket transport         api/app/routers/pipecat_ws.py
  → VAD (Silero)                        api/app/voice/vad.py
  → speech gate (drop silence + echo)   api/app/voice/gate.py
  → STT (Deepgram or Sarvam)            api/app/providers/{deepgram,sarvam}/stt.py
  → TutorProcessor                      api/app/tutor/engine/processor.py
      ├─ SessionWriter (DB shell)       api/app/tutor/session/writer.py
      ├─ dialogue.evaluate_answer       api/app/tutor/pedagogy/dialogue.py
      ├─ coaching ladder/continuation   api/app/tutor/pedagogy/coaching.py
      └─ lesson policy / completion     api/app/tutor/pedagogy/policy.py
  → CachedSpeechMixin (L1 PCM cache)    api/app/voice/cached.py
  → WebSocketTTSSink → browser          api/app/tutor/engine/processor.py
```

## Package map

| Package | Owns |
|---|---|
| `app/tutor/` | the turn engine, pedagogy, session persistence, language profiles, text helpers |
| `app/providers/` | one package per vendor (`sarvam/`, `deepgram/`) plus the live builder registry |
| `app/voice/` | word marks/timing, speech text, VAD, gate, recorder, catalog, clip assets, L1 cache |
| `app/core/` | authorization and the session cost ledger |
| `app/platform/` | the LLM client and object storage |
| `app/content/` | chapter material ingestion |
| `app/routers/` | HTTP and websocket transport |

Adding a provider is a new `providers/<vendor>/` module plus one entry in
`providers/registry.py`. Adding a language is a new `tutor/language/<code>.py`
profile plus one entry in `tutor/language/registry.py`; `VOICE_LANGUAGES`, the
voice catalog, the STT maps and the aligner derive from it.

### How to extend

**A provider.** Add `providers/<vendor>/stt.py` (or `tts.py` / `live_tts.py`)
with a `build_live(request) -> service` using `providers.base.SttRequest` or
`TtsRequest`. Register the builder in `providers/registry.py` and add the
provider name to `config.STT_CHOICES` / `TTS_CHOICES` if it should be
selectable. The router has no provider branch to edit.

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

- **Grading** is pure and lives in `dialogue.evaluate_answer`. It matches each
  point exactly on content words, then returns landed/missing labels, the
  coaching line, and the completion plan.
- **The ladder and the continuation** are pure and live in `coaching.py`.
  `continuation_span(question, heard)` is the only place a stall inside the
  model answer becomes words; it returns token indices, not a re-tokenised
  string.
- **Turn-taking** is `TutorProcessor`: VAD, the one pause deadline, echo
  suppression, barge-in, reveal ordering and the DB hand-off. It owns timers,
  not wording.
- **Persistence** is `SessionWriter`: buffered turns/observations, one commit
  at a question boundary.

## One pause, one decision

Both providers end a turn at **2.0 s** (`deepgram_endpointing_ms`,
`deepgram_turn_silence_s`, `sarvam_stt_silence_ms`). At the deadline
`_decide_pending` makes one choice:

- the fragment continues the model answer → say the next few words and keep the
  turn open;
- otherwise → grade.

A thinking pause is never graded as a turn. A provider final is accumulated as a
segment; the local VAD has the last word on whether the child is still speaking.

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

`voice/catalog.py`, the live STT maps, the aligner, the Deepgram read-back
voices, the one-shot read-back route, `tutor/pedagogy/content.py` and
`tutor/pedagogy/recast.py` all derive from this registry, so a voice and its
cache key cannot disagree. Only two branches remain language-shaped: which
authored prompt/hint field is read, and the terminal mark. If a language later
needs different *logic* (morphology, a different LLM policy), add a strategy to
the profile; do not subclass the tutor.

## Stored speech

The compiler stores one WAV per static line (prompt, hint, model answer, each
point, verdicts, compiled follow-ups), addressed by text + voice + pace, with
canonical word marks (`stt-nova3-v1` when the Deepgram alignment pass succeeds,
`envelope-v1` otherwise). The live cache keeps the decoded PCM in L1.

A continuation is **not** a new line. `TutorProcessor` slices the already-warm
answer clip from the echoed word's `start_ms` to the last continuation word's
`end_ms`, and `CachedSpeechMixin.play_clip` queues that PCM directly. A missing
clip, envelope-only marks, or a token mismatch falls back to ordinary
synthesis.

## What is deliberately not here

- No device-side clip cache: "preloaded" means compiled on the server and warm
  in the server's L1.
- No per-language tutor subclass. The state machine is one implementation.
- The legacy `/ws/sessions` runner (`routers/ws.py`) still carries the keyless
  browser path and duplicates some policy. It is a retirement candidate; the
  Pipecat route is the supported live tutor.
