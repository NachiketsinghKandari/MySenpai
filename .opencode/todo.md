# Todo

- [ ] Phase-wise implementation of compacted-session plans
  - [/] Flow-wise UI update mapped to backend (Auth→Home→Learn→Recite→Report→Upload→Teacher) — batch 1 done 13 Dec (G20/G21/G4, voice-word gate, A1 shell, U3 dictation, S4 assignment-edit, Tara removal, paper ruling + --mg tokens; map in docs/flow-backend-map.md). Remaining: Phase 2 sheet migration, Phase 3 L3 wire field + mic states, Phase 4 SR backend, Phase 5 U2 skeletons, Phase 6 A2/E1/teach­er restyle
  - [x] PRD 003 — repo-wide capability scan vs Stitch (have / build / Stitch-behind / extra)
  - [x] Phase 0 — Inventory + baseline gates (tsc/test clean, canvas fresh downloads verified)
  - [x] Phase 1 — Frame completion pass: rebuild L3 partial-feedback mobile+desktop to spec (strip, no inline exchange), add D21 brand bar to doubts-board both frames, reconcile DECISIONS §6 / REVIEW rows
  - [ ] Phase 1b — Frame SR1 nothing-due empty state mobile+desktop (needs Stitch composer creation)
  - [/] Phase 2 — App token/type migration O5: --lamp-* to Marigold & Ink D3/D4, app paper ruling (canonical --mg-* + aliases + body ruling + legacy var remap + D21 header done 13 Dec; per-sheet migration remains)
  - [ ] Phase 3 — Recite core app parity: L1 double-Start, L3 sentence strip in app, mic checking/off glyphs + error ring, week-strip lit days from API
  - [ ] Phase 4 — Spaced review app: /review route, SR1 picker, SR2 shell reuse, SR3 hold, due-queue API, Senpai recommended tag
  - [x] Phase 5 — Upload app parity: U2 reading states (steps+skeletons+cancel, 13 Dec) + U3 check-answers (per-question mic dictation via useAnswerDictation)
  - [/] Phase 6 — Auth A1 single-column + A2 join (done 13 Dec), report E1 anatomy (learn links restored; full anatomy remains), doubts/progress/class-board app routes, teacher page anatomies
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
