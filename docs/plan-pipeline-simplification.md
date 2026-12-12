# Pipeline simplification plan

Status: in progress. Owner: Nachiket. Written 8 Dec 2026 after four read-only audits
(endpointing, tutor object/language, core size, audio preload).

The goal: one student, one tutor, precompiled audio, one pause rule, one small decision core.
Everything else is an adapter. Remove dead weight first, then change behaviour, then split the
object.

## Progress (8 Dec 2026)

| Phase | State | Notes |
|---|---|---|
| 0 Guardrails | done | baseline 572 passed; new pause-decision, continuation-span and language tests |
| 1 Delete junk | done | `LiveCoach`, dead copy keys, `cue_of`, `complete_message`, `tutor_name` attr, dead config, unused readback/reveal helpers |
| 2 One 2.0 s pause | done | both providers accumulate finals; `_decide_pending` is the single nudge-or-grade decision; fast path and `transcript_looks_complete` deleted |
| 3 Slice the answer clip | done | `continuation_span`, `slice_pcm`, `play_clip`; aligned marks only, live speech fallback |
| 4 Language profiles | partial | `tutor/language/` is the one registry (one data module per language); `VOICE_LANGUAGES`, the catalog, STT maps, aligner, read-back voices and `natural_list` derive from it; `pause_parts` splits on `।`. The `Tutor`/`TutorOut`/`Say` object split is **not** done. |
| 5 Core extraction | not started | `tutor_core.py` would need the turn-taking rewrite that Phase 4 deferred. |
| 6 Naming + adapters | done | modules named by subject/role; `providers/contracts.py` and `READBACK_TTS`; 602 tests |
| 7 One socket | done | `/ws/sessions` and `VoiceRunner` deleted; browser STT/TTS run as text-only providers inside the Pipecat route; shared `ws_admission.py` |

The pause/overlap/language work is the user-visible simplification. The object split and the
~266-line core remain the architecture branch; they are behaviour-neutral and deserve their own
change with the 597-test suite as the guard.

### Folder migration (8 Dec 2026)

The flat `api/app/services/` package (39 files) is gone. Paths in the phase lists below are
historical; the current tree is:

```
api/app/
  tutor/       engine/tutor_processor.py, pedagogy/, session/, language/, text_utils.py
  providers/   contracts.py, registry.py,
               sarvam/{config,errors,streaming_stt,rest_tts,streaming_tts}.py,
               deepgram/{streaming_stt,readback_tts,word_alignment}.py
  voice/       word_marks, word_timing, speech_text, voice_activity, speech_gate,
               origin_policy, session_recorder, voice_catalog, speech_assets,
               cached_speech, audio_maintenance
  core/        authorization, session_cost
  platform/    llm_client, object_storage
  content/     ingestion
  routers/     HTTP and websocket transport
```

`services/` no longer exists. Adding a provider is a `providers/<vendor>/` module plus one
`providers/registry.py` entry; adding a language is `tutor/language/<code>.py` plus one registry
entry. See `docs/architecture.md`.

### Naming and adapter pass (8 Dec 2026)

- Every module is named for its subject and role: `database.py`, `settings.py`,
  `api_schemas.py`, `word_marks.py`, `speech_assets.py`, `tutor_processor.py`,
  `grading.py`, `lesson_policy.py`, `live_tutor_ws.py`.
- `providers/contracts.py` defines `SttRequest`, `TtsRequest`, `ProviderError`,
  `LiveSttBuilder`, `LiveTtsBuilder` and `ReadbackVoice`.
- `providers/registry.py` owns `LIVE_STT`, `LIVE_TTS` and `READBACK_TTS`. The live and
  read-back routers import only the registry; no vendor class or provider string branch.
- Read-back adapters expose `media_type`, `cacheable`, `synthesize` and `stream`, so the
  route has one response path.
- Module docstrings state ownership and the invariant; long rationale lives in
  `docs/architecture.md`, not in code comments.

## Decisions

1. **Language is a profile, not a subclass.** Only two things branch by language in code: which
   `prompt_*`/`hint_*` field is read, and the terminal mark (`।`). Everything else is data (voice,
   language code, pace, STT language/mode, alignment hint, readback voice, copy, punctuation).
   A `MarathiTutor` subclass would inherit the whole ~2,000-line state machine and override a
   config row. Instead: one frozen `LanguageProfile` per language, one `Tutor` composed from it.
   If a language later needs genuinely different *logic* (Marathi morphology, Hinglish roman
   output, a different LLM policy), add a strategy hook on the profile — do not subclass.
2. **One pause number.** 2.0 s for every provider and every language. One timer decides: continue,
   nudge, or grade. Delete the 1.4 s fast path and the English-only trailing-word heuristic.
3. **The overlap is a slice, not a sentence.** The answer clip is already in L1 with word marks.
   Play `marks[start].start_ms … marks[end-1].end_ms` instead of synthesizing text.
4. **Pure core + adapters.** `tutor_core.py` (Turn → decide → Move) is pure and ~250 lines. The
   transport (frames, timers, echo, barge-in) and the DB shell stay adapters.
5. **One transport contract.** `TutorOut` (send / say / speaking). Pipecat and the browser socket
   are two implementations; the legacy `ws.py` runner stops owning policy.

## Target shape

```
routers/live_tutor_ws.py ── builds ──▶ Tutor.for_session(...)
                                       ├─ Lesson   (db, session, chapter, questions, progress, index)
                                       ├─ Voice    (LanguageProfile + Settings → voice, code, pace, terminal)
                                       ├─ Copy     (authored strings for the language)
                                       └─ TutorOut (PipecatOut | BrowserOut)
Tutor.start/hear/pause/silence/repeat/hint/readback/finish/speak(kind=Say.*)
        │
        └── tutor_core.decide_turn(question, Turn) -> Move   (pure, no DB, no frames)
```

A call site becomes one line:

```python
tutor = Tutor.for_session(db=db, user=user, session=session, out=pipecat_out, ledger=ledger)
...
await tutor.hear(text, source="deepgram")
await tutor.speak(line, kind=Say.NUDGE)   # echo off, 0.3 s pause, deduped
```

## Phases

Each phase is independently shippable and must leave the suite green. Do not combine phases 2 and 5.

### Phase 0 — Guardrails (no code change)

- [ ] Record baseline: `cd api && .venv/bin/python -m pytest -q` (572 passed), `cd app && npm test`,
      `cd app && npm run build`, audit `--page`.
- [ ] Add a test that fails if a spoken line is neither compiled nor declared dynamic
      (`docs` decision 3). This is the missing guard from the audit.
- [ ] Add a `docs/` note only after behaviour settles (see Docs map).

### Phase 1 — Delete junk (no behaviour change)

Target: remove ~360 lines and the dead config surface.

- [ ] Delete `api/app/services/live_coach.py` (157 lines). Remove the import and
      `self.live_coach = LiveCoach()` (`pipecat_tutor.py:59,384`). Keep the deterministic pause
      path; rename `_schedule_live_coach`/`_run_live_coach*` to `_schedule_pause_nudge`/`_run_pause_nudge*`
      so "live coach" no longer names two things.
- [ ] Delete config keys with zero readers: `live_coach_interval_ms` (`config.py:198`),
      `barge_in_confirm_ms` (`config.py:215`). Keep `live_coach_cooldown_s` only if the renamed
      pause nudge still uses it; otherwise rename it `pause_nudge_cooldown_s`.
- [ ] Delete `question_content.cue_of` (`:81-92`), its export, and the `coaching.py:15` import.
- [ ] Delete `coaching.complete_message` (`:802-803`) and its export.
- [ ] Delete `VoiceRunner._start_readback` (`routers/browser_voice_ws.py:324`; no callers) and
      `TutorProcessor._schedule_reveal_fallback` (`pipecat_tutor.py:1353`) and
      `SessionWriter._record_live_coach` (`session_writer.py:293`).
- [ ] Remove `self.tutor_name` from the tutor (`pipecat_tutor.py:313`); `transcripts.py` reads the
      setting directly.
- [ ] Move the hardcoded `min_speech_duration_ms=250` (`routers/live_tutor_ws.py:223`) into `Settings`.
- [ ] Audit copy keys: keep only keys actually read. Expected dead: `cue_only`, `rung2`, `repeat`,
      `remaining_bare`, `advance`. `advance_generic` is in `FIXED_COPY_KEYS`; decide keep (compiled)
      or remove from both. Add a test that every `_COPY` key is read by at least one code path.
- [ ] `_awaiting_echo` is written in app code and read only by tests (`test_readback.py` many
      asserts). Do **not** delete in this phase; fold it into the Phase 4 readback rework.
- [ ] Run ruff (`--select E9,F`) and the full suite.

Docs: none yet, except `AGENTS.md` if a removed env key was documented. Search `.env.example`,
`README.md`, `docs/prd/002-tts-cache-reliability.md`.

### Phase 2 — One pause, 2.0 s (behaviour change)

The current bug: on Sarvam, `_reset_pending_timer` returns immediately for non-Deepgram, so every
thinking pause is graded as a turn. English uses 2.0 s endpointing plus a 2.4 s backstop plus a
1.4 s fast path; Indic uses Sarvam's 2.5 s.

- [ ] `config.py`: `sarvam_stt_silence_ms = 2000`, `deepgram_turn_silence_s = 2000`,
      `deepgram_endpointing_ms = 2000`, `stt_tail_ms = 2400`.
- [ ] Delete `turn_confirm_fast_s`, `transcript_looks_complete`, `_TRAILING_OPEN_WORDS`, and the
      fast-path branch; `_confirm_window_s` returns `turn_silence_s` unconditionally.
- [ ] Remove the provider early-return in `_reset_pending_timer` (`pipecat_tutor.py:1809-1810`).
      Every provider appends to `_pending_stt`; one confirm timer grades. Keep Deepgram
      `speech_final` as an immediate commit, but never grade Sarvam on the pause alone.
- [ ] One timer, one decision. At the deadline: if the merged text is a prefix/continuation of the
      answer and not complete → nudge; else → grade. Delete the separate 4 s pause timer and the
      `recent_nudge` suppression. Set the nudge at 2.0 s (same deadline), not 1.0–1.2 s extra.
- [ ] `main.py:67-72`: raise the warning threshold to 1.5 s.
- [ ] `.env.example`: `SARVAM_STT_SILENCE_MS=2000`, `DEEPGRAM_TURN_SILENCE_S=2.0`, `STT_TAIL_MS=2400`.
- [ ] Tests: a Sarvam pause mid-answer must not grade; an English pause grades at 2.0 s; a
      too-short transcript still routes to the nudge.

Deepgram question (answer, keep in docs): Deepgram **STT** (Nova-3) covers hi/mr and endpointing is
provider-side, so `STT_PROVIDER=deepgram` gives one endpointing mechanism for all four languages.
Hinglish stays `en-IN` for Roman-script tokens. Deepgram **TTS** is English-only, so TTS stays
Sarvam for Indic. The code already has `DEEPGRAM_LANGUAGES` for all four; only the default routing
prefers Sarvam for Indic. Switching the default is a product/cost call (0.68 vs 0.49 ₹/min), not a
refactor.

Docs: `README.md` (turn-taking/pause), `review/in-place/README.md` (pause vs grade),
`docs/prd/002` if the tail/gate numbers are stated, `.env.example`.

### Phase 3 — Overlap from the preloaded clip

- [ ] `continuation.continuation_span(question, heard) -> ContinuationSpan(start, end, text)`; index
      into `marks.words`, match per token with `same_word`, never re-split the authored text.
      `expected_continuation` becomes `return span.text if span else ""`. The default span
      re-speaks the last three words (token count) and adds the next two content words
      (content-word count; glue is included).
- [ ] Use `model_answer(question)`, not `expected_answer`, as the clip/text source.
- [ ] `tts_assets.TTSClip.slice_pcm(start_ms, end_ms) -> TTSClip` (clamp exactly like `slice_wav`).
- [ ] `cached_tts.CachedSpeechMixin.play_clip(clip, *, text)`; count as `cached=True`.
- [ ] Wire `tutor.play_clip = tts.play_clip` in `routers/live_tutor_ws.py`.
- [ ] Nudge: if the answer clip is L1-warm, `marks_source == stt-nova3-v1`, span valid → slice;
      else `speak()` fallback. Key `_said_lines` on the span so the same stall can be echoed twice.
- [ ] Tests: span indices, slice bounds, fallback when marks are `envelope-v1`, two stalls at the
      same word.

Docs: `README.md` stored-speech section (overlap is a slice, zero marginal cost),
`review/in-place/README.md` continuation section, `docs/prd/002` classification (static vs dynamic).

### Phase 4 — Tutor object + language profiles

- [ ] `api/app/services/languages.py`: `LanguageProfile` (code, label, tts_voice, tts_code, pace
      mode, stt_pipecat, stt_deepgram, stt_mode, align_code, readback_provider, prompt_field,
      hint_field, terminal, copy). One registry, derived from `VOICE_LANGUAGES`. Replace the six
      per-language tables (`voice_catalog`, `pipecat_ws.STT_LANGUAGES`/`DEEPGRAM_LANGUAGES`,
      `alignment._LANGUAGE_CODES`, `deepgram_tts.VOICE_BY_LANGUAGE`, `voice.SARVAM_READBACK_LANGUAGES`).
- [ ] `Voice` and `Copy` frozen records built from the profile + `Settings`; pass to `Tutor`.
- [ ] `Lesson`: owns session/chapter/questions/progress/index + `_run_db`; `Tutor` never reads
      `session.language` (14 sites) again.
- [ ] `TutorOut` protocol; `PipecatOut` owns `TTSSpeakFrame` and `FrameDirection.DOWNSTREAM`.
- [ ] `Tutor` with `start/hear/pause/silence/repeat/hint/readback/finish/speak(kind=Say.*)`;
      `Say` table replaces the 8 keyword args at 18 `speak()` call sites.
- [ ] Shrink `TutorProcessor` to the frame adapter (~150 lines). Remove `prefetch`/`clip_for`/
      `on_speaking_changed` hand-wiring.
- [ ] `VoiceRunner` becomes `BrowserOut` + `Tutor` (or is deleted — product call; the keyless demo
      path is its only reason to exist).
- [ ] Fix `speech_text.pause_parts` to split on `।` (terminal from `Voice`).
- [ ] `Tutor.for_session(...)` and `Tutor.for_language(...)` are the one-call constructors; this
      is the ergonomic win a per-language class was meant to give, without forking the machine.
- [ ] Delete `_awaiting_echo` with the readback rework; delete the now-unused `readback` mode flags
      that duplicate it.
- [ ] Tests: a fake `TutorOut` replaces the 35-attribute `object.__new__` stub; add a
      `test_languages.py` that every language resolves voice/copy/prompt/punctuation.

Docs: `AGENTS.md` (stack/adapter note), `README.md` (architecture), `mysenpai.md` only if the tutor
copy rules change. Add `docs/architecture.md` (one page) with the target diagram.

### Phase 5 — Core extraction

- [ ] `api/app/services/tutor_core.py`: `Turn`, `Move`, `points`, `spoken`, `prompt_text`,
      `model_answer`, `match`, `state_of`, `trap_hit`, `continuation`, `next_line`, `decide_turn`,
      `_close`, plus moved-unchanged `plan_completion`, `correction_load`, `settle_readback`.
      Faithful target ~266 lines; ~200 only if traps/near-miss/continuation wording are cut.
- [ ] `tutor_phrases.py`: the copy/help/stop/next tables (~385 lines of data).
- [ ] `Lesson.apply(turn) -> Move`; adapters only copy fields and buffer turns.
- [ ] Do **not** touch the timers in this phase. The recent fixes live in grade → nudge → reveal →
      advance ordering.
- [ ] Tests: the existing 572 are the guard; add direct `decide_turn` table tests.

Docs: `review/in-place/README.md` (decision contract), `README.md` (where the decision lives),
`docs/architecture.md`.

## Deletion list (the "junk")

| Item | Lines | Evidence |
|---|---:|---|
| `services/live_coach.py` + import + instance | 157 | `.consider()` has zero callers |
| `routers/browser_voice_ws.py` `VoiceRunner` | ~740 | second tutor; delete or reduce to `BrowserOut` |
| `_start_readback` (both) | 55 | tests only; `VoiceRunner` copy has no callers |
| `_schedule_reveal_fallback`, `_record_live_coach` | 20 | no callers |
| `_awaiting_echo` | ~10 writes | write-only in app; tests only (fold into Phase 4) |
| `cue_of`, `complete_message`, `tutor_name` attr | ~20 | re-exported, never read |
| Dead copy keys | ~24 | `copy[...]` sites are only 5 keys |
| Dead config keys | 2 | `live_coach_interval_ms`, `barge_in_confirm_ms` |
| Duplicate helpers | ~430 | `chunk_labels_from`/`_chunk_display`, 4 content-word walks, comparison matcher |

## Docs map (must change with the code)

| Change | Doc |
|---|---|
| pause numbers, one-turn rule | `README.md`, `review/in-place/README.md`, `.env.example` |
| overlap = slice | `README.md` (stored speech), `review/in-place/README.md`, `docs/prd/002` |
| junk/config keys removed | `.env.example`, `README.md`, `docs/prd/002` |
| Tutor object + profiles | `docs/architecture.md` (new), `README.md`, `AGENTS.md` |
| core extraction | `docs/architecture.md`, `review/in-place/README.md` |
| any UI/copy change | re-run `/design-review`, update `mysenpai.md` only if rules change |

## Verification (every phase)

```bash
cd api && .venv/bin/python -m ruff check --select E9,F app tests
cd api && .venv/bin/python -m pytest -q
cd app && npm test && npm run build
node .opencode/skills/interface-craft/scripts/audit-ui.mjs --page=app/src/pages/RecitePage.tsx
python3 scripts/smoke.py --base http://127.0.0.1:8010   # needs a running server
```

## Risks

1. Phase 2 changes when a turn is graded; the pause/nudge cancellation is subtle.
2. Phase 3 shares the playback queue; a wrong clip plays the wrong words. Key strictly on the
   resolved `model_answer` clip and fall back on any doubt.
3. Phase 4 changes the test seams; keep `TutorOut.send/say` and `Lesson.db_runner` shaped like the
   current `send/speak/_run_db`.
4. Phase 5 is a product-feature decision, not a line-count target: 200 lines requires cutting
   traps, near-miss correction, or the continuation wording.
5. Deepgram-for-all is a quality/cost decision. Do not change the default silently; document the
   `STT_PROVIDER` override.

## Open questions

- Is the 2 s pause a grade, a nudge, or a single decision that picks one? (Plan says: one decision
  at the same deadline.)
- Resolved: the span re-speaks the child's last three words, starting from the authored word
  before the last matched content word. Hindi/Marathi step past a leading postposition.
