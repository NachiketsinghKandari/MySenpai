# Flow → backend map

Every screen in the Marigold & Ink overhaul, the endpoint it actually calls,
and what is honest to build on today's backend. Companion to
`docs/prd/003-product-capability-map.md` (the audit) — this file is the
working map the UI is built against, flow by flow.

Rule: **no screen ships against an endpoint that does not exist.** Where the
backend is missing, the row says so and the UI waits (or the backend row is
built first, in that order).

## Student flow

| # | Screen (route) | Backend call | Status |
|---|---|---|---|
| 1 | Sign in `/login` | `POST /api/auth/login` | **Built** — A1 single-column shell (380px, mark, serif heading, one gold `Sign in`); demo accounts dev-only |
| 2 | Create account `/signup` | `POST /api/auth/register` | **Built** — same A1 shell; role/class/language fields unchanged |
| 3 | Join class `/join[/:token]` | `POST /api/classes/join` | **Built** — A2 shell (back arrow, serif title, tracked code field always visible, `Code from your teacher` chip on token links, brick-edge error notice) |
| 4 | Home `/` | `GET /api/home` | **Fixed** — `current_question_index` restored to `HomeRecentSession` (schema+serializer+type), so `Continue: Question N of M` is exact; streak now written by `finalize_lesson` (IST days, weekends rest) instead of rendering a never-incremented 0 |
| 5 | The answers `/learn/:id` | `GET /api/chapters/:id/study`, `GET /api/voice/tts` | **Fixed** — Hinglish `prompt_hinglish` branch restored (was lost in the PR #15 rebase) |
| 6 | Recite `/recite/:id` | `POST /api/sessions` (create-or-reuse) → `WS /ws/pipecat/sessions/:id` → `POST /api/sessions/:id/end` | Wired; Tara removed (D12); **L3 wire field + strip built 13 Dec** — spoken `assistant` frames carry optional `continuation {tokens, heard_up_to, span_start, span_end}`; `PartialStrip` renders heard/just-spoken/remainder zones (live voice-session verification still owed). Mic six states extracted to `MicDock` (`Try again`/`Mic off` copy keys pending ruling) |
| 7 | Report `/report/session/:id` | `GET /api/sessions/:id` | **Built** — full E1 anatomy 13 Dec (pending-first rows, Landed/To practise blocks, skeleton/error/empty states; screenshot-verified 390/1440, empty state). Transcript/model-prose blocks + coverage % await backend fields — not fabricated |
| 8 | Spaced review `/review` (SR1–SR3) | `GET /api/review/due` + `question_review_states` (P0+P1 built 13 Dec, ships dark) | **Owner rulings:** ladder 1/3/7/14/30 (assisted=clean, no weekend roll); mix = most-overdue language, strict due order; filtered per-teacher visibility; all visible practised questions in universe. P2 mixed sessions + P3 picker + P4 RecitePage review mode built 13 Dec (API suite 1016; SR1/setup screenshot-verified seeded API incl. nothing-due; live SR2/SR3 session unverified). **0012 FK bug fixed 13 Dec** (renumbered from 0010 at rebase #4 behind main's 0009_chapter_submissions) for local SQLite (env FK toggle outside txn + scoped foreign_key_check + stale-tmp recovery; boot-proven on DB wedged by the pre-fix crash). Populated Turso/libsql rebuild remains a documented limitation (0004 precedent) — needs a live-Turso approach before that deploy path |
| 9 | Upload `/upload` | `GET /api/materials/limits` → `POST /extract-job` → poll → `POST /import` | **Built** — per-question 44px dictation mic; U2 reading state (step card + 72px skeletons, no spinner, quiet Cancel that abandons the wait token-safely and keeps the chosen material) |
| 10 | Doubts `/doubts` | **none** | **Blocked** on Appendix D rulings + backend (G2) |

## Teacher flow

| # | Screen (route) | Backend call | Status |
|---|---|---|---|
| 11 | Studio `/teacher` | `GET /api/teacher/overview`, `GET /api/teacher/chapters` | **Built** — S1 first-run + S2 working studio 13 Dec (follow-up queue from overview fields only; screenshot-verified seeded API) |
| 12 | Upload `/teacher/upload` | same materials pipeline as #9 | Same as #9 (shared `UploadPage`) |
| 13 | Chapter editor `/teacher/chapters/:id` | `GET/PATCH …/chapters/:id`, `PUT …/questions/:qid`, edit-by-instruction propose/apply | **Built** — S7 gate strip + summary card + S8 assign sheet 13 Dec on existing endpoints (edit-by-instruction sheet anatomy remains; panel skin done) |
| 14 | Class `/teacher/classes/:id` | roster/invite/assignments endpoints | **Built** — assignment edit UI (title/due/open-close) now calls the shipped `PATCH /api/teacher/assignments/:id`, which previously had no caller |
| 15 | Student `/teacher/students/:id` | `GET /api/teacher/students/:id` | Wired |
| 16 | Session review `/teacher/sessions/:id` | `GET /api/teacher/sessions/:id` + audio | **Built** — S10 summary-first anatomy 13 Dec; speed chips 1×/1.5×/2× kept; native audio player retained |

## Cross-cutting

| Item | Backend | Status |
|---|---|---|
| Paper ruling (D5) | — (CSS) | **Built** — one `.055` rule every 28px on `body` background, fixed; opaque cards cover it as on canvas |
| Tokens (D3/D4, O5) | — (CSS) | Canonical `--mg-*` tokens defined in `learn.css`; `--lamp-*` now alias them; all sheet usages migrated to `--mg-*` names 13 Dec (300 renames, alias definitions remain). Legacy `--cream/--teal/--amber/--coral` already carried Marigold hex; remapped display font to Crimson, radii to 13/22, sage/shadows neutralised, all focus rings to 2px ink |
| Brand bar (D21) | — (CSS) | **Built** — `.site-header` is now the 56px solid surface bar with one hairline (no blur/tint); sprout mark + account popover unchanged |
| Highlighter | — (CSS) | Retired — marker underline removed globally; words carry themselves |
| `/api/voice/word` | visibility-gated | **Fixed** — chapter visibility check (`visible_chapter`), 404 otherwise |
| Account (X-05) | `GET/PATCH /api/auth/me` | Partial — delete-account endpoint still missing (G12) |
| Install (X-10) | PWA (`sw.js`, manifest) | Shipped; login row kept, quiet |
| XP | computed in `finalize_lesson`, exposed in payloads | Still server-side only; never rendered (D10). Eradicate-vs-amend ruling still open (PRD §9) |

## Recite notes (why L3 is not in this pass)

L3's sentence strip needs, per word of the model answer: heard-so-far,
next-2–4-words, remainder. **Wire field built 13 Dec:** the spoken
`assistant` frame now carries optional `continuation {tokens, heard_up_to,
span_start, span_end}` (`tutor/pedagogy/continuation.py:continuation_wire`),
absent when nothing is spoken; slot-correction turns carry no field. Strip
UI built 13 Dec (`PartialStrip.tsx` extracted component; `RecitePage.tsx`
shrink-only 2339→2335; live voice-session screenshot still owed). Coverage % still has no backend number (grading is
chunk-land/miss; the semantic `coverage.py` grader is dormant) — showing
`69%` would invent D9's 60/40 formula, so it stays hidden pending ruling.

## Verification (this pass)

- API: `test_lesson_completion` (streak unit + exactly-once), `test_voice_word_route` (visibility), `test_home_recent_session_is_the_card_shape` (new int) — pass.
- App: `tsc --noEmit`, 96/96 tests, `npm run build`, clarity ratchet PASS
  (new code extracted: `useAnswerDictation`, `AssignmentEditModal`,
  `ComparisonOrKeyPoints` — no baseline raises).
