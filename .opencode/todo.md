# Todo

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

## Round 1 hackathon readiness (live reliability)
- [x] Wire semantic coverage as fallback-only grading (union with deterministic; dormant in coverage.py)
- [x] Voice intents: repeat, meaning/doubt (pin-and-resume), go back
- [x] Chemistry/formula demo coverage (spoken accepts)
- [x] Verify: api tests + off-script cases; report deck numbers affected
- [ ] Deck numbers: revise pitch-crisp.html cost slides from ledger aggregate (Private/mysenpai/deck)
