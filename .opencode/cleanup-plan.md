# Cleanup spree plan

Four read-only audits (frontend TS/TSX, CSS, backend Python, tests/scripts) produced the
inventory. This file is the execution plan. Finding IDs (F1, D2, X1, …) refer to those
audit reports.

## Ground rules

- One pass = mechanical, low-risk changes that existing tests (or `tsc` / the clarity
  ratchet) can verify. Anything needing a new test or a design decision goes to Phase 2.
- File ownership is exclusive per agent so parallel edits never touch the same file.
- Each agent runs only targeted checks. The orchestrator runs the full gates at the end.
- Intentional separations are out of scope: per-vendor providers, per-language profiles,
  per-page API modules, page-specific mobile stylesheets.
- Ratchet: baselined files may shrink, never grow. New code stays under 800 lines/file
  and 60 lines/function.

## Phase 1 (this pass) — four execution agents

### Agent A · frontend TS/TSX
Owns: `app/src/lib/**`, `app/src/components/**`, `app/src/pages/**`, `app/src/App.tsx`.

- F5 remove unused `RecitationCopy` fields (`readNav`, `practiceNav`, `chapterModeLabel`,
  `learnChapterNotReady`, `notices.backHome`) from interface + en/hi/mr tables.
- F6 delete unused exports: `questionLanguageFor`, `friendlySpeechError`,
  `myClassesRequest`, `updateAssignmentRequest` (and the orphaned `ExamLanguage` import).
- F17 delete `RedirectHome` (it is `RedirectTo to="/"`).
- F7 `plural(count, singular, plural?)` in `lib/plural.ts`, replace 27 `n === 1 ? '' : 's'`.
- F8 `PLAYBACK_SAMPLE_RATE` / `CAPTURE_SAMPLE_RATE` exported from `lib/recitationAudio.ts`.
- F15 one private `istFormatter(options)` in `lib/time.ts`.
- F16 one `cleanPoints(points, max)` + `MAX_KEY_POINTS` shared by upload and teacher chapter.
- F14 `prefersReducedMotion()` in `lib/motion.ts`.
- F13 `ConversationTurns` component for the two identical render blocks in `RecitePage`.
- F11 type dedup: `PrimaryLanguage` alias, `SessionStatus`, `VoiceProvider`/`SttProvider`,
  `AuthResult`.
- F19 local `applyAuthResult` in `lib/auth.tsx`.
- F18 `AuthBrand` and `FormError` atoms (auth pages + form-error paragraphs).

### Agent B · CSS
Owns: `app/src/*.css`.

- T2 fix `.recite-conversation-body:focus-visible` (undefined `--gold`).
- D1 one `.form-error`; remove unreferenced `.form-warning`.
- D2 one `.spin` + one keyframes.
- M1/M2/D3/D4 delete rules that a later stylesheet always overrides (modal @620, header,
  toast-stack, 390 brand/nav).
- X1 delete confirmed-dead selectors (mixed layout lists, `.teacher-stat-icon`,
  `.submissions-table`, `.source-card`, `.generated-card`, `.recite-language-card`,
  `.blob`, `@keyframes mic-glow`, `.empty-illustration.small`, `.modal-sm/.modal-lg`,
  `.chapter-mode-button`, `.summary-speed`, `.segment-button`). Do not touch `.modal-md`
  or `.modal-actions` (reverse case needs a TSX decision).
- K1 collapse seven enter animations to `fade-in` + `rise-in`.
- F1 one `--focus-ring` token; T2 uses it.
- A1 delete `.avatar-teal` (base already teal); make `.button-amber` share the primary
  rule via a grouped selector (no TSX change).
- B1 merge the duplicated `.learn-page .button-primary` / `.sayback .button-primary`.
- W1 shared `.spoken-word` for answer-reveal and sayback words.
- S1 install sheet reuses the modal backdrop/panel rules via grouped selectors.
- H1 radius/pill tokens for `999px`/`50%`/`13px` repeats.

### Agent C · backend Python
Owns: `api/app/**`, `api/migrations/**`.

- D1 one `content/prompt_fragments.py` for `_fragments_enabled` / `_append_parts`
  (five byte-identical copies).
- D2 `_add_columns(table, additions)` for the eleven `_ensure_*` helpers in `database.py`.
- D3 `SessionWriter._observe(...)` + one progress/final event helper in `tutor_processor`.
- D6 teacher session query + grouping helpers.
- D7 `stored_audio(db, session_id)` / `progress_rows(db, session_id)` beside
  `session_state` in `api_serializers.py`.
- D8 `_span_bounds(...)` shared by `slice_wav` / `slice_pcm`.
- D9 `_marks_unavailable(exc)` for the two readback 404s.
- C1 derive the primary-language Literal from `tutor/language/preference.py`.
- C2 `text_utils.required_token()`.
- C3 `Settings.is_local`.
- C4 one `PLAYBACK_REASONS` / `MAX_PLAYBACK_ID_CHARS`.
- C5 `text_utils.split_sentences`.
- C6 one `_clean` shared by ingestion and question_write.
- X1 delete dead `current_classroom` / `active_assignment` serializers.
- X2 delete dead `enrolled_class_ids`.
- X4 drop the dead `ImportError` fallbacks (keep monkeypatch seams).
- X5 inline `_assignment_for`.

### Agent D · tests and scripts
Owns: `api/tests/**`, `app/src/test/**`, `api/scripts/**`, `scripts/**`.

- X1 fix `scripts/smoke.py` stale `/ws/sessions` branch (route was deleted).
- D1 `factories.login/register` + `teacher_headers` fixture in conftest; drop ~8 copies.
- D2 `api/scripts/_smoke_common.py` (base URLs, login, end sessions, start session,
  next event); keep each script's scenario.
- D4 `app/src/test/renderRoot.tsx` (`mountReact`, `flushAsync`).
- D6 `factories.seeded_question(...)`.
- D7 one `factories.FakeObjectStorage(root=None, fail=False)`.
- D8 shared `_tone` fixture, `factories.llm_settings`, reuse `factories.settings`; delete
  the duplicated Deepgram speed assertion.
- X2 drop unused `client` fixture args.
- T1 fold the duplicate AnswerReveal case into the first test.
- T3 slot-correction test asserts the ordering property, not the literal tuple.

## Phase 2 backlog (not this pass)

Needs new tests or review: F1 `useAsyncResource`, F3 `useFocusTrap`, F12 `safeStorage`,
CSS T1 palette unification, C1 chips, R1 studio rows, Q1 breakpoint consolidation,
backend D4 grading matcher, D5 auth/session authorization, S1 schema bases, X3 legacy
Sarvam STT, test D3 Hindi/Marathi parametrization, D5 `make_tutor`, and the P1–P7
complexity splits (one at a time, ratchet baseline updated only after a shrink).
F2 (`RecitePage`, 2,348 lines) is a multi-pass project of its own.

## Verification gates (orchestrator, after all agents return)

1. `cd app && npm run build`
2. `cd app && npm test`
3. `cd api && .venv/bin/python -m pytest`
4. `python3 scripts/check_code_clarity.py`
5. `node .opencode/skills/interface-craft/scripts/audit-ui.mjs --all`
