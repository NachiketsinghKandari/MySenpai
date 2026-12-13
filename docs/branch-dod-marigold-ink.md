# Branch DoD — Marigold & Ink overhaul (`feat/student-marigold-ink`)

Status: **branch-specific exit criteria**, 13 December 2026.
Branch: `feat/student-marigold-ink` · PR #16 (draft, target `main`) · HEAD `201fb6e`
(= `checkpoint/working-app`). Companion docs: `docs/flow-backend-map.md` (screen →
endpoint map), `docs/prd/003-product-capability-map.md` (capability audit),
`docs/design/DECISIONS.md` (D1–D23 register), `.opencode/todo.md` (phase ledger).

Scope: this DoD gates **promotion of PR #16 to ready/merge only**. `main`/prod stay
untouched until the owner explicitly promotes. Rebased onto `origin/main`
(`4fdd4db`, voice hardening + dedup) on 13 December 2026: 22 commits ahead,
0 behind; pre-rebase fallback kept at `checkpoint/pre-rebase-3`. Remaining
Phase 7 items: retag `checkpoint/working-app`, force-push, live-session smoke.

Rule carried over from the flow map: **no screen ships against an endpoint that
does not exist.** Blocked flows are documented below, not faked.

## 1. Exit gates

### Promotion hygiene

- [ ] Rebased onto current `origin/main`, zero conflicts, PR #16 mergeable
- [ ] `checkpoint/working-app` retagged to the final HEAD to be merged
      (demo/submission fallback is preserved before any rebase or merge)
- [ ] Working tree clean; PR #16 draft → ready **only on the owner's explicit call**

### Automated gates

- [ ] `cd app && npm run build`
- [ ] `cd app && npm test` (96/96 at HEAD `201fb6e`)
- [ ] `npx tsc --noEmit` clean
- [ ] API: `tests/test_api.py`, `tests/test_lesson_completion.py`,
      `tests/test_voice_word_route.py` pass
- [ ] `python3 scripts/check_code_clarity.py` PASS with **no baseline raises**
      (`app/src/pages/RecitePage.tsx` 2,352-line baseline is shrink-only;
      new code is extracted, per `useAnswerDictation`, `AssignmentEditModal`)
- [ ] `node .opencode/skills/interface-craft/scripts/audit-ui.mjs --page=<changed page>`
      per changed page: 0 hard bans, at most 2 un-authored soft tells per screen;
      eight-point review run and one accessory removed per UI change

### Design invariants (per screen, DECISIONS D1–D23)

- [ ] One gold primary action per view; never the same destination linked twice
      above the fold; Home always one tap via the sprout mark (no tab bar)
- [ ] Gold = action, jade = progress only, brick = recording/error; no new hue;
      flame is the streak glyph only; mic playfulness via motion, not hue
- [ ] No XP/rank/percentile/podium display, no Tara/mascot, no confetti, no emoji
      icons, no `Sparkles`, no decorative blobs/gradients/glows, no text wordmark
- [ ] Marigold & Ink tokens only (`--mg-*` canonical in `app/src/learn.css`;
      legacy sheets migrated off `--lamp-*` names — see §2 cross-cutting)
- [ ] States designed: loading, empty, error, disabled, focus, 320px,
      reduced-motion, muted, 200% text

### Backend honesty

- [ ] Every built screen maps to a real endpoint in `docs/flow-backend-map.md`
- [ ] Live-session smoke against the real backend, end to end:
      all-correct → chime → read-back → completion hold → streak increments;
      partial path → no chime → read-back → chime when landed
      (hybrid `RecitePage.tsx` has never been live-smoked)
- [ ] Screenshots at 390px and 1440px for every changed authed screen
      (Home/Learn/Report/Teacher/Upload-review need a live API)

## 2. Screen ledger

App today: 13 routes, all lazy in `app/src/App.tsx` — `/login`, `/signup`,
`/join[/:token]`, `/`, `/learn/:chapterId`, `/recite/:chapterId`,
`/report/session/:id`, `/upload`, `/teacher`, `/teacher/upload`,
`/teacher/chapters/:id`, `/teacher/classes/:id`, `/teacher/students/:id`,
`/teacher/sessions/:id`. Canvas: 95 Stitch frames (47M/48D) — **framed ≠ built**.
Screenshot-verified 13 Dec against an isolated seeded API (demo accounts):
Home, Report empty state, Studio, Chapter, Session at 390px, spot-checked at
1440px. Populated report rows and the live Recite loop remain unverified.

### Built to spec on this branch

| Screen | Route | Backend | Notes |
|---|---|---|---|
| A1 Sign in | `/login` | `POST /api/auth/login` | Single-column 380px shell, one gold `Sign in`; demo accounts dev-only; screenshot-verified 390px + 1440px |
| A1 Create account | `/signup` | `POST /api/auth/register` | Same A1 shell; role/class/language fields unchanged |
| A2 Join class | `/join[/:token]` | `POST /api/classes/join` | Back arrow, serif title, tracked code field always visible, token chip, brick-edge error |
| U1/U2/U3 Upload + check answers | `/upload`, `/teacher/upload` | materials limits → extract-job → poll → import | U2 reading state (steps card, 72px skeletons, quiet Cancel) + U3 per-question 44px dictation mic into the same answer field; Phase 5 done (`.opencode/todo.md:12`) |
| E1 Session report | `/report/session/:id` | `GET /api/sessions/:id` | Full anatomy 13 Dec: pending-first rows, separate Landed/To practise blocks, skeleton/error/empty states. Gaps: transcript/model-prose blocks + coverage % pending backend fields (not fabricated) |
| S1/S2 Studio | `/teacher` | teacher overview/chapters | Built 13 Dec: first-run state, follow-up queue from honest overview fields, one gold slot. Gaps: queue wording limited to overview data, no doubts count on wire |
| S7 Chapter editor + S8 Assign sheet | `/teacher/chapters/:id` | chapter/question endpoints, assignments | Gate strip + assign sheet built 13 Dec on existing endpoints. Gap: edit-by-instruction sheet anatomy (panel skin done) |
| S10 Session detail | `/teacher/sessions/:id` | teacher session + audio | Summary-first anatomy built 13 Dec, speed chips kept. Gap: native audio player retained |
| Square mic six states | inside `/recite/:id` | WS session | `MicDock` extracted 13 Dec (checking/off/error glyphs); RecitePage shrank. Pending ruling: `Try again`/`Mic off` copy keys |

Fixed/restored on this branch — correct behaviour, **not** full frame parity:
Home exact `Continue: Question N of M` (`current_question_index` on
`HomeRecentSession`) and streak now written by `finalize_lesson`; R1 Hinglish
`prompt_hinglish` branch; E1 `/learn/:chapter?q=:question` links and D7
Play/Pause labels; S4 assignment-edit UI on shipped
`PATCH /api/teacher/assignments/:id`; Tara avatar removed from live Recite (D12);
`/api/voice/word` visibility-gated. Cross-cutting built: D21 56px solid brand bar,
D5 paper ruling on `body` background, canonical `--mg-*` tokens (with `--lamp-*`
aliases), sprout brand mark, legacy display/radius/focus remap.

### Wired to backend, parity restyle pending (Phases 2/3/6)

| Screen | Route | Backend | What's missing |
|---|---|---|---|
| H1/H2 Home | `/` | `GET /api/home` | Week-strip lit days still derived from the streak count (`app/src/components/InkWeekStrip.tsx`), not real activity days |
| R1 The answers | `/learn/:id` | study + voice TTS | Function complete; anatomy polish only |
| L2/L4/L4a/L4b/L5/L6/L7 Recite core | `/recite/:id` | sessions + `WS /ws/pipecat/sessions/:id` | Core loop, cues, held completion, L3 strip shipped; L1 primer still pending (below); live voice session never smoked |
| S4 Class detail | `/teacher/classes/:id` | roster/invite/assignments | Assignment edit built; page anatomy pending |
| S9 Student detail | `/teacher/students/:id` | `GET /api/teacher/students/:id` | Wired; anatomy restyle pending |
| X-06 NotFound, X-08 Loading, X-10 Install | fragments in `app/src/App.tsx` | PWA shipped | Exist but legacy-styled, not frame parity |
| Cross-cutting tokens | all sheets | — | Usages migrated 13 Dec (300 renames, zero visual delta); `--lamp-*` alias definitions remain in `learn.css` for later cleanup |

### Pending — not built (no route and/or no backend)

| Screen | Route | Blocker |
|---|---|---|
| L1 First-run primer | inside Recite first card | Phase 3 app work (primer inside first card, per D22) |
| Coverage % (L3 strip shipped) | inside Recite | Strip UI **built** 13 Dec (`PartialStrip`, 8 wire tests; API suite 986 pass) — live voice-session screenshot owed; status-line copy English-only pending keys. Coverage % still has no backend number (chunk grading only; `coverage.py` dormant; D9 60/40 unverified) — stays hidden pending ruling |
| Mic checking / off / error states | Recite dock | Phase 3 (checking 3-dot, off slash, error ring; square mic six states, D6) |
| SR1–SR3 Spaced review | `/review` — does not exist | **Design approved 13 Dec, rulings recorded** (ladder 1/3/7/14/30; most-overdue language + strict order; filtered per-teacher view; all visible practised in universe). P0+P1 **built** 13 Dec (migration 0011, review states + ladder, due endpoint, backfill CLI; 21 tests, API suite 1007). P0–P4 **built** 13 Dec (API suite 1016; filtered teacher views; SR1/setup screenshot-verified, live SR2/SR3 unverified). **0012 FK bug fixed** for SQLite 13 Dec (renumbered at rebase #4; boot-proven on the wedged DB); populated-Turso upgrade still needs a live-Turso migration approach before deploy on that path. SR1 nothing-due frame also pending (Phase 1b) |
| D1–D3 Doubts + S11 doubts board | `/doubts` — does not exist | No backend; blocked on Appendix D rulings (8 questions) |
| Progress / class board P1/P2 | — | No route/backend; O4 keep-or-drop ruling open |
| X-05 Account and settings + delete-account | header account popover only | `GET/PATCH /api/auth/me` exists; delete-account endpoint missing (G12) |
| X-07 Offline, X-09 Generic error | — | Spec-only states; X-10/X-11 spec'd 13 Dec, not yet built as screens |

13 Dec 2026 owner rulings R1–R5 (DECISIONS D24) — docs + Stitch landed; app code by parallel agents, integrator verifies:

- R1 navbar spread within the capped 1180px measure: D21 layout bug fix, no decision or canvas change; code verification at integration.
- R2 auth split at ≥1024px (A1 login/signup): spec rewritten in `student-screens.md`; Stitch `Student Sign In (Desktop)` and `Create Account (Desktop)` updated to story panel + 380px form column (re-download verified byte-identical); mobile A1 verified single-column with no panel, untouched.
- R3 `Other chapters` (H1 home): spec heading renamed from `Also assigned`; Stitch `Student Home (Desktop)` renamed (verified; focus card otherwise byte-identical). `Student Home` mobile has no chapter-list heading — nothing to rename, left untouched.
- R4 routing: student home canonical `/home` in D24 + specs (`/` redirects students; teacher `/` → `/teacher` unchanged); app routing lands with the parallel code agents.
- R5 recite setup (L1): spec desktop amended to the full 1120px row; Stitch `First-Run Mic Primer (Desktop)` updated to 1120 container, text-left/button-right start card, mic note below (primer copy kept; verified).

13 Dec 2026 post-D24 rulings (DECISIONS D25) — app code landed by parallel agents, integrator verifies:

- Minimal L3 card: question + live student transcript + mic dock only. Model strip, word-count/next line, coverage line and points-said deleted from the card (`PartialStrip.tsx` deleted, RecitePage net −64 before mic change); feedback voice-only, model answer still in L4 reveal. Continuation wire kept, no longer rendered.
- One history surface: small (~128px) always-visible scrollable transcript box below the card (auto-scroll existing); transcript sheet modal + desktop side history removed. L3 Stitch frames rebuilt to match (mobile + desktop) — canvas update at integration.
- Mic tap while Listening = stop & check (browser `recognition.stop()` flush; pipecat 8×100ms silence burst → VAD stop → pending flush; nothing-heard tap aborts to idle). Browser path harness-tested (stopCalls/transcript frame/checking state); pipecat burst has no automated proof — live voice smoke owed.
- Upload U1 desktop enforced: 720px column, drop zone `width:100%` (240px centred ≥1024px), disabled primary quiet + reason line. Spec already matched; code-only fix, no canvas change owed (U1 frames already show this measure).

13 Dec 2026 post-session rulings (DECISIONS D26) — app code landed by integrator:

- Dock pill: listening/speaking now a compact bars+label pill (~172×56); idle square mic 72px. Stop-&-check / interrupt tap semantics unchanged; pipecat burst still live-unproven (owner session: red square read as doing nothing).
- Red Pause/Play: 44px brick button on the focus bar toggles a client-side pause (audio stopped/dropped, capture stopped ungraded, auto-listen gated, typed controls hidden, paused panel with gold Resume + quiet End replaces the dock). End session keeps the leave-sheet confirm; stop-square glyph retired for a Power icon. Canvas recite frames owed the same topbar/dock update.
- Placement correction (D27, same day): End session is the red topbar button; Pause/Play moved into the dock beside the mic (old brick-square spot); the added topbar pause button removed.

## 3. Owner rulings blocking build (PRD 003 §9)

- [ ] D22 zero-tap auto-advance vs gold `Next question` on L4 frames (G8)
- [ ] XP: eradicate server-side computation or amend register to internal-only
      (XP still computed in `api/app/tutor/pedagogy/completion.py`, never rendered)
- [ ] Doubts Appendix D (8 questions) — sizes G2
- [ ] Poem scope (G17): stanza recitation/read-back in pilot or not
- [ ] O1 Stitch design-system card (MCP rejects updates) · O2 placement/level-check
      flows · O3 mic checking/error frames vs CSS-only · O4 participation board
      keep-or-drop · O6 unify the three six-question sample sets
- [ ] REVIEW Batches 1–6 sign-off — design-done gate, independent of app build

## 4. Promotion sequence

1. Phase 3: continuation-indices WS field (backend tests first) → L3 strip +
   coverage honesty ruling; mic six states; L1 primer; D22-vs-`Next` ruling
2. Phase 6 remainder: teacher anatomies (S1/S2 Studio, S7 gate strip, S10),
   full E1 anatomy — endpoints all exist
3. Phase 4: spaced-review backend design → `/review` UI (SR1–SR3)
4. Phase 2 remainder: migrate every sheet's `--lamp-*` names to `--mg-*`
5. Phase 7: rebase onto `origin/main` (renumber any unapplied branch
   migrations behind applied main revisions and sweep every revision
   reference in docs/tests/docstrings — rebase #4 precedent: SR chain is
   now 0009_chapter_submissions → 0011_spaced_review → 0012; **rebase #5
   done 13 Dec onto `d711e84`**: main had absorbed 0011 (identical) and a
   Turso-fixed 0012 (PR23–PR25) plus 0013_question_section, so branch
   duplicate migrations were dropped, main's fixed 0012/env kept, branch
   FK regression tests renumbered onto 0011/0012 and kept beside main's;
   Turso verified stamped 0012 (no downgrade); gates green, see commit), retag
   `checkpoint/working-app`, full §1 gates + live-session smoke +
   authed screenshots at 390px/1440px
6. Mark PR #16 ready and merge **only on the owner's explicit call**

## Rebase #6 onto origin/main e3b0d3d (PR #26)

Rebased 13 Dec 2026 onto `e3b0d3d` (weekly streak + tiered XP + Sarvam tail
fix). PR #26 supersedes the branch's D11 day-streak (now weeks from
`activity_days`, migration 0014) and the branch's no-XP reading of D10 (now
tiered XP: 10 first completion / 5 repeat / ≤5 partial). Main's amended
D10/D11/D16 win in the register; branch D22–D27 stand. XP tiers land
backend-only on branch surfaces — no new XP UI yet, pending owner UI ruling
(D10 says shown on home, report, account). Branch spaced-review and voice
code survive; review sessions still earn no XP, and a review completion
records an activity day. Single migration head: 0014_activity_days.
