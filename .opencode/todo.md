# Todo

- [ ] Phase-wise implementation of compacted-session plans
  - [/] Flow-wise UI update mapped to backend (Auth→Home→Learn→Recite→Report→Upload→Teacher) — batch 1 done 13 Dec (G20/G21/G4, voice-word gate, A1 shell, U3 dictation, S4 assignment-edit, Tara removal, paper ruling + --mg tokens; map in docs/flow-backend-map.md). Remaining: Phase 2 sheet migration, Phase 3 strip UI + L1 primer, Phase 4 SR backend (Phase 5 U2/U3 done; Phase 6 E1 + teacher anatomies built 13 Dec, screenshot-verified seeded API)
  - [x] 13 Dec owner rulings R1–R5 + recite-setup screenshot fix landed (D24: navbar spread, auth split, /home, Other chapters, 1120px setup row; Stitch frames updated) — integrator verified build/screenshots 13 Dec
  - [x] 13 Dec post-D24 rulings (D25): minimal L3 card (strip/counts deleted, PartialStrip gone), scrollable transcript box below card replacing sheet/side history, mic listening-tap = stop & check (browser tested; pipecat silence-burst live smoke owed), upload U1 desktop 720px/full-width drop zone — integrator verified gates + screenshots + L3 Stitch rebuild 13 Dec
  - [x] Rebase #5 onto origin/main d711e84 done 13 Dec (main absorbed SR 0011/0012 + Turso fix + 0013; branch duplicates dropped, silent losses restored incl. LearnPage ChapterModes; clarity extractions TeacherQuestionFields/UploadQuestionCard/UploadSourceSection; gates: build, 150/150 app, API 1051, ruff E9,F, clarity PASS; local DB boot-proven at 0013; Turso stamp verified 0012, no downgrade) — NOT pushed, PR #16 still draft
  - [x] 13 Dec post-D25 rulings (D26/D27): compact bars+label dock pill replacing the 88px brick stop-square (tap = stop & check unchanged); Pause/Play brick square in the dock (old red-button spot) with paused panel (gold Resume); End session is the red topbar button (Power icon, leave-sheet confirm kept) — integrator verified tests + screenshots; recite Stitch frames owed the same update
  - [x] PRD 003 — repo-wide capability scan vs Stitch (have / build / Stitch-behind / extra)
  - [x] Phase 0 — Inventory + baseline gates (tsc/test clean, canvas fresh downloads verified)
  - [x] Phase 1 — Frame completion pass: rebuild L3 partial-feedback mobile+desktop to spec (strip, no inline exchange), add D21 brand bar to doubts-board both frames, reconcile DECISIONS §6 / REVIEW rows
  - [ ] Phase 1b — Frame SR1 nothing-due empty state mobile+desktop (needs Stitch composer creation)
  - [/] Phase 2 — App token/type migration O5: --lamp-* to Marigold & Ink D3/D4, app paper ruling (canonical --mg-* + aliases + body ruling + legacy var remap + D21 header done 13 Dec; per-sheet --lamp-*→--mg-* migration done 13 Dec, 300 usages; alias definitions remain)
  - [/] Phase 3 — Recite core app parity: L3 wire field + mic six states done 13 Dec (continuation key on spoken assistant frames; MicDock extraction, RecitePage shrink-only). Remaining: L1 primer (D22 ruling), week-strip real lit days, strip/mic copy keys, live-session smoke
  - [/] Phase 4 — Spaced review: design approved + owner rulings 13 Dec (ladder, most-overdue language/order, filtered teacher view, full universe). P0+P1 built 13 Dec (migration 0011, states+ladder, due endpoint, ships dark); P2+P3+P4 built 13 Dec (SR1/setup screenshot-verified seeded API; live SR2/SR3 owed). 0012 FK bug fixed for SQLite 13 Dec (renumbered at rebase #4 behind main 0009; boot-proven on wedged DB; populated-Turso caveat remains)
    - [x] P0+P1 backend (api/ only): migration 0011, review_state, due endpoint, backfill, tests
    - [x] P2 backend (api/ only): migration 0012, review session creation, filtered teacher views, tests
    - [x] P3 frontend (app/ only): /review SR1 picker, home entry, Senpai recommended tags, tests
    - [x] P4 frontend (app/ only): RecitePage review mode SR2/SR3, tests (139 total)
  - [x] Phase 5 — Upload app parity: U2 reading states (steps+skeletons+cancel, 13 Dec) + U3 check-answers (per-question mic dictation via useAnswerDictation)
  - [/] Phase 6 — Auth A1+A2 done; E1 anatomy + teacher S1/S2/S7/S8/S10 anatomies built 13 Dec (screenshot-verified seeded API 390/1440). Remaining: doubts/progress/class-board routes, E1 transcript/% backend fields, S4/S9 anatomies, X-05 account+delete
  - [/] Phase 7 — Rebase onto origin/main when PR #15 merges, full gates, mark PR #16 ready

---

## Main-session ledger (merged from PR #17 branch, 13 Dec 2026)

## Phase 1 backend pipeline (segregate/correct/textbook/glossary/recite)
- [x] Read current ingestion/materials/models/migrations/tests
- [x] Schema migration: textbook_text, glossary, page transcript/kind/discard, recite units
- [x] New pipeline module: segregate pages, correct notes vs textbook, build units/glossary
- [x] Wire extract/import endpoints; keep backward compat
- [x] Tests + live smoke on Mangalyaan and Hindi poem sample folders
- [x] Cloze/transform exercises (dash blanks, voice changes; printed answers only)

## Phase 2 limits & ingestion
- [x] PDF upload support (rasterize pages)
- [x] Background job for extract with progress polling
- [x] Multi-chapter grouping in segregation (primary chapter drives import; other lessons discardable per page)

## Phase 3 review UI
- [x] UploadPage: segregation view, correction diffs, discard/restore pages, glossary + units preview
- [x] Marigold & Ink audit + screenshots per AGENTS.md definition of done
