# Todo

## Phase 1 backend pipeline (segregate/correct/textbook/glossary/recite)
- [x] Read current ingestion/materials/models/migrations/tests
- [x] Schema migration: textbook_text, glossary, page transcript/kind/discard, recite units
- [x] New pipeline module: segregate pages, correct notes vs textbook, build units/glossary
- [x] Wire extract/import endpoints; keep backward compat
- [x] Tests + live smoke on Mangalyaan and Hindi poem sample folders
- [x] Cloze/transform exercises (dash blanks, voice changes; printed answers only)

## Phase 2 limits & ingestion (next)
- [ ] PDF upload support (rasterize pages)
- [ ] Background job for extract with progress polling
- [ ] Multi-chapter split import

## Phase 3 review UI (next)
- [ ] UploadPage: segregation view, correction diffs, discard/restore pages, glossary + units preview
- [ ] Marigold & Ink audit + screenshots per AGENTS.md definition of done
