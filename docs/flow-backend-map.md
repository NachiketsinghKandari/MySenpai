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
| 6 | Recite `/recite/:id` | `POST /api/sessions` (create-or-reuse) → `WS /ws/pipecat/sessions/:id` → `POST /api/sessions/:id/end` | Wired (server-side reuse makes `?session=` links resume); Tara avatar removed (D12); L3 sentence strip needs a wire field for continuation indices — **not faked** (see §Recite notes) |
| 7 | Report `/report/session/:id` | `GET /api/sessions/:id` | **Fixed** — `/learn/:chapter?q=:question` deep links restored per pending question; listen-back gained the D7 visible `Play`/`Pause` label beside the icon |
| 8 | Spaced review `/review` (SR1–SR3) | **none** — no due queue, no session kind tag, session is single-chapter | **Blocked**: needs backend design (mixed-chapter session) before any UI; D23 locked |
| 9 | Upload `/upload` | `GET /api/materials/limits` → `POST /extract-job` → poll → `POST /import` | **Built** — per-question 44px dictation mic; U2 reading state (step card + 72px skeletons, no spinner, quiet Cancel that abandons the wait token-safely and keeps the chosen material) |
| 10 | Doubts `/doubts` | **none** | **Blocked** on Appendix D rulings + backend (G2) |

## Teacher flow

| # | Screen (route) | Backend call | Status |
|---|---|---|---|
| 11 | Studio `/teacher` | `GET /api/teacher/overview`, `GET /api/teacher/chapters` | Wired; Marigold token remap applied globally (serif display, paper ruling, ink focus rings, flat highlighter) — page-level restyle to S1/S2 anatomy still pending |
| 12 | Upload `/teacher/upload` | same materials pipeline as #9 | Same as #9 (shared `UploadPage`) |
| 13 | Chapter editor `/teacher/chapters/:id` | `GET/PATCH …/chapters/:id`, `PUT …/questions/:qid`, edit-by-instruction propose/apply | Wired, app-ahead of design (framed 13 Dec) |
| 14 | Class `/teacher/classes/:id` | roster/invite/assignments endpoints | **Built** — assignment edit UI (title/due/open-close) now calls the shipped `PATCH /api/teacher/assignments/:id`, which previously had no caller |
| 15 | Student `/teacher/students/:id` | `GET /api/teacher/students/:id` | Wired |
| 16 | Session review `/teacher/sessions/:id` | `GET /api/teacher/sessions/:id` + audio | Wired; speed chips already 1×/1.5×/2× |

## Cross-cutting

| Item | Backend | Status |
|---|---|---|
| Paper ruling (D5) | — (CSS) | **Built** — one `.055` rule every 28px on `body` background, fixed; opaque cards cover it as on canvas |
| Tokens (D3/D4, O5) | — (CSS) | Canonical `--mg-*` tokens defined in `learn.css`; `--lamp-*` now alias them. Legacy `--cream/--teal/--amber/--coral` already carried Marigold hex; remapped display font to Crimson, radii to 13/22, sage/shadows neutralised, all focus rings to 2px ink |
| Brand bar (D21) | — (CSS) | **Built** — `.site-header` is now the 56px solid surface bar with one hairline (no blur/tint); sprout mark + account popover unchanged |
| Highlighter | — (CSS) | Retired — marker underline removed globally; words carry themselves |
| `/api/voice/word` | visibility-gated | **Fixed** — chapter visibility check (`visible_chapter`), 404 otherwise |
| Account (X-05) | `GET/PATCH /api/auth/me` | Partial — delete-account endpoint still missing (G12) |
| Install (X-10) | PWA (`sw.js`, manifest) | Shipped; login row kept, quiet |
| XP | computed in `finalize_lesson`, exposed in payloads | Still server-side only; never rendered (D10). Eradicate-vs-amend ruling still open (PRD §9) |

## Recite notes (why L3 is not in this pass)

L3's sentence strip needs, per word of the model answer: heard-so-far,
next-2–4-words, remainder. The client today receives progress *chunks*
(point labels + states) and the full answer only at reveal. The continuation
span (`tutor/pedagogy/continuation.py`) computes token indices server-side
but they never reach the wire. Honest L3 = one additive WS field (model
answer tokens + heard prefix) on the existing coach/progress frame, then
the strip UI. Coverage % likewise has no backend number (grading is
chunk-land/miss; the semantic `coverage.py` grader is dormant) — showing
`69%` today would be inventing D9's 60/40 formula. Both are Phase 3 work
behind that wire field, not UI-only changes.

## Verification (this pass)

- API: `test_lesson_completion` (streak unit + exactly-once), `test_voice_word_route` (visibility), `test_home_recent_session_is_the_card_shape` (new int) — pass.
- App: `tsc --noEmit`, 96/96 tests, `npm run build`, clarity ratchet PASS
  (new code extracted: `useAnswerDictation`, `AssignmentEditModal`,
  `ComparisonOrKeyPoints` — no baseline raises).
