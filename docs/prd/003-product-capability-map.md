# PRD 003 — Product capability map: what the repo has, what Stitch promises, what neither has

**Status:** audit complete; implementation not started (feeds Phases 1b–7 of `.opencode/todo.md`)  
**Addendum 13 Dec 2026:** §6 items "edit-by-instruction" and "PWA install" have since been caught
up in Stitch — S7-state spec + mobile/desktop frames (95 frames, REVIEW Batch 10), X-10 install
and X-11 text-only session spec'd in `stitch-global.md`. The audit text below is unchanged.
**Addendum 2, 13 Dec 2026:** PR #17 (textbook source pipeline) merged after this audit — PDF
pages, background extract jobs with polling, multi-chapter segregation/grouping, correction
diffs and cloze exercises in UploadPage, recitation units. §3.3/§5 upload rows predate it:
Phase 5 is now chrome parity (U2 skeleton states, U3 per-question dictation) on the new
pipeline, not pipeline construction. Branch rebased onto the new main the same day; gates green.
**Addendum 3, 13 Dec 2026 (flow-wise pass, branch-local):** G20/G21 fixed (Hinglish prompt
branch, `/learn?q=` chips, `current_question_index` restored to `HomeRecentSession`); G4 streak
now incremented in `finalize_lesson` (IST consecutive days, weekends rest, only when a question
completed); `/api/voice/word` visibility-gated; A1 sign-in/signup single-column shell; U3
per-question dictation mic (browser STT into the import state); S4 assignment-edit UI on the
shipped PATCH; Tara avatar removed from live recite; D5 paper ruling on body background +
canonical `--mg-*` token aliases. Working map: `docs/flow-backend-map.md`. Still blocked by
design, not faked: SR backend (mixed-chapter session), doubts, L3 strip (needs continuation
indices on the wire).
**Date:** 2026-12-13  
**Branch:** `feat/student-marigold-ink` (post-rebase onto `origin/main`, PR #15 merged)  
**Method:** three independent inventories (frontend `app/`, backend `api/`, design docs `docs/design/`)
cross-checked with targeted greps. Load-bearing claims below were re-verified directly, not taken
from the inventories on trust.

**Purpose.** The Marigold & Ink design migration cannot be finished before the demo/submission, but
the *idea* must stay organised. This PRD is the map: every capability the product has today, every
capability the Stitch design promises, where the design is behind the app, and where the app already
does things the design never asked for. Use it to choose what to build next; it does not itself
change any code or lock new decisions. `docs/design/DECISIONS.md` remains the authority.

---

## 1. Executive summary

MySenpai is much closer to the Stitch target than the frame count suggests, and further than the
route count suggests. The hard parts — the voice loop, grading, upload extraction, teacher review —
**already exist and are tested**. What is missing is concentrated in four places:

1. **Two whole features exist only as design**: spaced review (SR1–SR3, D23) and the doubts system
   (D1–D3 student, S11 teacher board). No backend model, route, or UI exists for either.
2. **The recite screen's feedback anatomy differs from spec**: the app shows "points said" chips;
   the locked design (L3) shows a serif sentence strip with a spoken prefix, next words, and a
   coverage line — and forbids idea chips on the child screen. The mic in the app is still a round
   orb; the design's square mic with six states exists only as dead CSS.
3. **Two numbers on Home are not real yet**: the streak column is never incremented by any
   production code (real accounts always see 0), and the week strip derives "lit days" from that
   dead count rather than from per-day activity.
4. **The design lags the app in a few valuable places**: teacher edit-by-instruction with an audit
   trail, the installable PWA, and the whole observability/cost layer have no Stitch screen — and
   should not wait for one.

Headline counts:

| Surface | Count |
|---|---|
| Frontend routes (pages) | 13 pages, 11 student/teacher paths + auth/join |
| Backend HTTP endpoints | 33 (incl. `GET /api/health`, `GET /api/config`; counted from route decorators, 13 Dec 2026) |
| WebSocket endpoints | 1 (`/ws/pipecat/sessions/{id}`) |
| Database tables | 16 |
| Frontend tests | 96 tests / 16 files |
| Backend tests | ~799 test functions / 72 files |
| Stitch inventory | 93 frames, 47 unique screens (46 mobile + 47 desktop) |
| Design sign-off | 12 of 48 REVIEW rows Approved; Batches 1–6 still Pending |

---

## 2. Product frame (from the design register)

- **Positioning:** a school notebook, not a game. Teacher uploads a textbook chapter, checks six
  questions, assigns it. Child taps once, hears the question, answers aloud, sees exactly which
  words landed and which are left — before the teacher ever hears it. No score, no lives, no rank,
  nothing lost by answering badly (`docs/design/stitch/stitch-global.md:20-27`).
- **Users:** student (grades 1–10, any board, phone-first, Hindi/Hinglish speech acceptable,
  written answers in the chapter language) and teacher (signs up on a phone between periods;
  reviews a recitation in ~40 seconds). **Parent is explicitly not a pilot user.** Admin is a
  script in the pilot (`teacher-screens.md:891-892`).
- **Non-goals (locked):** no percentile/rank/league/XP/podium for children (D10); no mascot (D12);
  no chat or free messaging — doubts are structured instead; no payments/pricing surfaces in the
  pilot; no dark mode (D19); no poem stanza editing yet.
- **Interaction law (D22):** one live session rendered as states, not routes. The happy path —
  speak → tutor reads the model answer → child reads back → next question — needs **zero taps**.
  Every button is a recovery path with a spoken equivalent. One history surface, never inside the
  question card. Completion holds; nothing auto-redirects.

---

## 3. What the repo already does

### 3.1 Frontend surfaces (`app/src/`)

Routing is a hand-rolled `if`-chain in `App.tsx:109-225` (no router library). Role walls are
absolute: a teacher hitting student paths (or vice versa) gets `NotFound`, not a redirect.

| Route | Screen | Capability today |
|---|---|---|
| `/login`, `/signup` | Auth | Real JWT login/register (roles: student/teacher segmented control). Dev-only demo accounts in the bundle source, stripped in prod. |
| `/join`, `/join/:token` | Join class | Public; token link or manual code (`POST /api/classes/join`). Checked before the auth gate. |
| `/` (student) | Home | Focus chapter card (Continue/Start/Practise again), progress rail, "Your chapters" list, week strip, most-recent session → report, Join another class. Data: `GET /api/home`, 30 s in-memory cache. |
| `/learn/:chapterId` | The answers (R1) | Question + model answer + key-point chips per question; per-question **Hear answer** (server TTS clip → browser TTS fallback, 8 s timeout); `?q=` deep-link scroll/focus supported (nothing in-app generates those links now); Start bar pinned when questions exist. |
| `/recite/:chapterId` | Recite (L1–L7 states) | The voice session — see §3.2. |
| `/report/session/:id` | Summary (E1 ancestor) | Per-question Landed / To practise chips (label→word-chunk text resolved), follow-up lines, **Listen back** playback of `mix` audio segments, Practise CTAs. No transcript for students. |
| `/upload` | Upload (student) | Photos or paste-text → extract → review/edit → import → lands on `/learn/:id`. Nothing saved until review passes. |
| `/teacher` | Studio (S1/S2) | Classes with copy-code, owned chapters, students, recent recitations; create-class modal. |
| `/teacher/upload` | Upload (teacher) | Same component as student upload; import lands on chapter editor. |
| `/teacher/chapters/:id` | Editor (S7) | Manual per-question edit (prompt/answer/key points/comparison sides, dirty-only saves) **plus AI edit-by-instruction**: dictate or type an instruction → proposal diff → apply with fingerprint + audit row (`QuestionEditPanel`). Shared-library chapters are read-only (`can_edit`). |
| `/teacher/classes/:id` | Class (S4) | Roster (remove student), assignments with submitted counts, invite modal (copy code/link, mint, rotate, revoke, add-by-email), set-assignment modal. |
| `/teacher/students/:id` | Student (S9) | Read-only: latest summary fold, chapters, session history. |
| `/teacher/sessions/:id` | Session review (S10) | Recording player (per-segment picker, 1×/1.5×/2× speeds, signed URLs), full transcript with IST clock + "Paused ≥3 s" markers, summary fold, per-question progress with excerpts. |

**Routes that do not exist** (all fall to `NotFound`): `/review` (spaced review), `/doubts`,
`/doubts/:id`, `/progress`, `/teacher/doubts`, `/teacher/new-class` (the create-class modal covers
the capability), `/admin/*`, `/settings`, `/profile`, password reset, email verification, a
student "my classes" page (the API helper `myClassesRequest` exists but has no caller).

Chrome today: `AppChrome` header (brand → home, teacher Studio link, account popover with
app-language switcher for students, Install row, Sign out). Recite/Learn are immersive (header
hidden). No tab bar.

### 3.2 The recite loop — the product's core, already built

`RecitePage.tsx` (2,352 lines) runs three stages — setup → live → ended — over one WebSocket
(`WS /ws/pipecat/sessions/{id}`). Server-driven turn loop:

- **Events in:** `ready` (provider selection), `question`, `assistant` (+ streamed PCM via
  `assistant.start/.audio/.end`), `transcript.partial/final`, `progress` (landed points),
  `thinking`, `speech.start/end`, `trap` (misconception), `answer.reveal` + `answer.reveal.end`,
  `readback.result`, `summary`, `error`.
- **Events out:** `audio` (16 kHz PCM16 base64 from an AudioWorklet), `transcript`
  (`source: typed|browser` for fallbacks), `readback`, `playback.done` (correlated, exactly once
  per reveal), `repeat`, `interrupt`, `ready`, `end`.
- **Reveal authority:** model-answer playback completion is owned solely by the clip source's
  `onended`, an explicit mic-tap skip (stop first, then ack `skipped` once), or a validated
  `answer.reveal.end`. Word highlighting resolves server word-marks → PCM energy → estimates
  (`lib/wordTiming.ts`); malformed marks degrade the highlight, never the flow.
- **Read-back:** word-by-word alignment (order-aware, Devanagari-safe) with typed fallback; the
  correct chime fires once when every word lands (`lib/readback.ts`, `Readback.tsx`).
- **Feedback cues:** synthesised WebAudio, no assets — correct = C5→G5, completion = C5/E5/G5
  (the accepted "fanfare"). Gesture-gated, one at a time, completion preempts, mute persists
  (`mysenpai:sound-muted`) and **mutes only the chimes, never the tutor voice**.
- **Typed fallback** is first-class: opens on mic denied/unsupported/insecure origin; blocked
  while a model answer is still playing so typing can't talk over it unheard.
- **Browser-provider mode:** with no server keys, the same socket runs text-only — browser STT
  sends transcripts, browser TTS speaks `assistant` text. The full grading/coaching loop still
  runs server-side. (Known dead contract: the client handles a `provider.error` event the
  backend never sends — fatal provider failures are absorbed server-side instead.)
- **Resume:** Home/Report link to `/recite/:id?session=…`, but `RecitePage` never reads that
  parameter. "Continue" works because `POST /api/sessions` reuses the student's active session
  for the chapter server-side. The setup screen's "Continuing your open session" string is
  effectively dead.

### 3.3 Backend (`api/`)

33 HTTP endpoints + 1 WebSocket (route decorators counted 13 Dec 2026; registration at
`app/main.py:141-151`). Grouped:

- **Auth** (`/api/auth`): register (rate-limited), login, `GET/PATCH /me` (only
  `primary_language` mutable). HS256 JWT, 7-day, role re-read from DB per request.
- **Catalog** (`/api`): `GET /api/home`, `/subjects`, `/chapters/{id}` (no answers),
  `/chapters/{id}/study` (answers — deliberately the only place the key is exposed).
- **Sessions** (`/api/sessions`): create-or-reuse, list (30), get, audio (best mix), per-segment
  audio, end → summary.
- **Classrooms**: student join (code or token link, expiry, rate-limited); teacher create class,
  rotate code, invite issue/revoke, add student by email, remove student, create assignment,
  `PATCH /api/teacher/assignments/{id}` (exists; **no UI calls it**).
- **Teacher studio** (`/api/teacher`): overview, chapters, chapter get/patch (re-language guarded),
  question PUT through one write funnel, class detail, student detail (enrolment-gated), session
  review (summary, progress, turns with timings, audio + transcript URLs).
- **Edit-by-instruction** (`teacher_edits.py`): propose (LLM, writes nothing) → apply
  (fingerprint check, server-computed override requirement, audit row with before/after).
- **Materials** (`/api/materials`): limits, `POST /extract` (photos persisted **before** any model
  call, so a failed extraction never loses pages; vision model per page, verbatim-span validation),
  `POST /import` (server-validated, no LLM needed; background enrichment best-effort).
- **Voice one-shots** (`/api/voice`): `GET /tts` (≤2400 chars, compiled-clip cache with
  ETag/304), `GET /word` (single word sliced from a compiled clip — **no visibility check on the
  question**; any signed-in user who knows a `question_id` can fetch its word audio. Low severity,
  but it should be gated like the study route).
- **Client metrics** (`POST /api/client-metrics`, unauthenticated, IP-limited): RUM/perf/error
  beacons, log-only store ("logs are the store until a real drain is in place").

**Voice pipeline:** Pipecat assembly in `live_tutor_ws.py` — mic recorder → Silero VAD →
SpeechGate (cuts streaming cost, preserves barge-in) → STT → `TutorProcessor` → TTS → sink.
Providers behind one registry (`providers/registry.py`): **Sarvam** (live STT + live TTS +
one-shot REST TTS), **Deepgram** (live STT Nova-3 with keyterm boosting; one-shot Flux TTS;
live TTS builder does not exist), **browser** (text fallback). Forced provider without keys is
rejected at startup, never silently downgraded. Cached speech (`voice/cached_speech.py`) serves
compiled clips from a bounded LRU and synthesises on miss; a daily `prewarm_audio` job compiles
the question bank with word marks.

**Pedagogy:** deterministic chunk grading (`grading.py` — exact/authored-accept/near-miss;
near misses never land a point; negation + trap guards), a stall ladder with a shared assistance
budget of 3 per question (`coaching.py`), one bounded LLM correction channel that may emit a
≤14-word fix and explicitly never grades or reveals (`comparison.py`), in-place slot correction
for one dropped required word, pause nudges, read-back that counts as *practice, never mastery*
(`readback.py`). A semantic LLM coverage grader exists but is dormant — "no production caller"
(`coverage.py:3-8`). **Open verification:** the register's D9 formula (`coverage = .6·word + .4·key`,
complete = 100% required words in order) has no direct counterpart found in `grading.py`; the
backend completes on chunk evidence. Phase 3 must confirm they agree before the L3 coverage line
is built on it.

**Data model (16 tables):** users, classrooms, enrollments, subjects, chapters, questions,
tts_assets, assignments, learning_sessions, question_progress, session_audio, turns,
session_artifacts, material_images, observations, question_edits. SQLite local / Turso hosted;
Alembic 0001–0006.

**Platform already shipped:** installable PWA (manifest + hand-written service worker: shell
network-first, hashed assets cache-first, `/api`+`/ws` never cached); client RUM beacons with
path/query sanitisation; server request-ids + `Server-Timing` + structured JSON logs with query
strings stripped (JWTs in audio URLs never reach logs); per-session cost ledger (₹/minute written
to `learning_sessions.cost`); object storage abstraction (R2/local/off) backing images, clips,
recordings; in-memory API cache on the client (30 s home, 5 min chapter/study, account-safe).

**i18n today — two systems, half-wired:** `recitationCopy.ts` (full en/hi/mr chrome for recite +
Learn; Hinglish chapters fall back to English copy) keyed by *chapter* language, and
`useUiCopy()` (7 app-language words) keyed by *user* preference — called but **unused** in Home,
Learn, and Report, whose chrome is hardcoded English. Question/answer content always comes from
the API in the chapter language.

**Tests:** frontend 96 tests (reveal-playback authority with fake socket/audio is the deep suite;
cues, readback alignment, cache, perf sanitisation, modal focus covered; auth pages, Home, Learn,
Upload, Report, and all teacher pages have **no** component tests). Backend ~799 test functions;
the pedagogy core (grading/coaching/readback ~340), providers, ingestion, and teacher edits are
deeply covered. Zero tests mention spaced review or doubts — there is nothing to test.

---

## 4. What Stitch promises (the design target)

`docs/design/DECISIONS.md` locks 23 decisions (D1 product frame … D23 spaced review). The ones
that create build work:

- **D6 mic:** 88px rounded square (72px desktop dock), six states (idle, listening = brick +
  stop square, checking = 3 static dots, off = brick slash, error = brick ring, disabled 45%).
  Never pill/orb/marigold/pulse. *App today: round orb with legacy classes.*
- **D9 grading display:** ordered words + coverage `%` with bands (100% jade / 50–99% mustard /
  0–49% brick); coverage describes words covered, never a grade.
- **D11 streak:** days, flame glyph + serif count + "days in a row"; week strip, weekends rest;
  no loss/freeze language. *Spec also demands data honesty: if the streak query is unshipped, hide
  the number — never seed one.*
- **D13 feedback:** correct → verdict (jade tick, corrected sentence, one gold Continue, quiet
  replay); L4a all-correct chime only when `complete:true`; completion holds (L7/L7a).
- **D21 chrome:** 56px sticky brand bar (sprout mark = home, account right) on every top-level
  screen; recitation focus bar has no logo; no wordmark anywhere.
- **D22 voice-first** (§2 above) — including "no `Next` required" and one history surface.
- **D23 spaced review:** due questions return in ~5/10-minute sessions, scope = mix everything /
  by subject / by chapter; SR2 reuses the L2 shell with review labels; SR3 = held completion;
  counts like any session (questions, words said, streak day); tagged **"Senpai recommended"**
  wherever sessions are listed, including teacher views. No XP, no missed-day copy.

**Screen inventory:** 47 unique screens / 93 frames (46 mobile + 47 desktop; admin desktop-only).

| Flow | Screens | Routes | Status in app |
|---|---|---|---|
| Arrive/auth | A1 sign-in, A2 join, X-02 signup, X-04 expired | `/login`, `/signup`, `/join[/:token]` | Exists; A1 single-column redesign pending (Phase 6) |
| Home | H1, H2 (no assignment) | `/` | Exists; streak data fake (see §5) |
| Upload | U1 capture, U2 reading, U3 check answers | `/upload` | Backend done; U2/U3 chrome + per-question mic missing (Phase 5) |
| Read/recite | R1 answers, L1 primer, L2 listening, L3 partial, L4 model+read-back, L5 typed, L6 mic-blocked (+L4a/L4b) | `/learn/:id`, `/recite/:id` | Core exists; L1/L3/mic anatomy gaps (Phase 3) |
| Completion | L7 (+L7a all-six, early-end, replay variants) | recite end state | Exists (`ReciteComplete`) |
| Report | E1 | `/report/session/:id` | Exists; anatomy differs from spec (Phase 6) |
| Spaced review | SR1 picker, SR2 session, SR3 complete (+ nothing-due state, designed but **unframed**) | SR1 `/review` **proposed** | **Missing entirely** (Phase 4) |
| Doubts (student) | D1 ask sheet (overlay), D2 my doubts, D3 detail | `/doubts`, `/doubts/:id` **proposed** | **Missing entirely** (Phase 6) |
| Progress / board | P1 my progress, P2 class board (teacher-gated, off by default) | **No route stated in any pack** | **Missing** (Phase 6); P1/P2 have rules (`stitch-global.md:309-330`) but no per-screen anatomy spec |
| Teacher studio | S1 zero-state, S2 studio, S3 create class, S4 class | `/teacher`, `/teacher/classes/:id`; S3 `/teacher/new-class` proposed | Exists (S3 as modal) |
| Teacher content | S5 upload, S6 review extraction (+reading), S7 editor, S8 assign | `/teacher/upload`, `/teacher/chapters/:id`; S8 `/teacher/chapters/:id/assign` proposed | Exists; S8 is a class-page modal in app (equivalent function, different IA) |
| Teacher review | S9 student, S10 session, S11 doubts board | `/teacher/students/:id`, `/teacher/sessions/:id`; S11 proposed | S9/S10 exist; **S11 missing** with doubts |
| Admin (later) | S12 read-only shared content | `/admin/chapters` proposed | Absent both sides — correctly deferred |
| Cross-surface | X-05 account, X-06 404, X-07 offline, X-08 loading, X-09 error, X-10 install | — | X-05 partial; X-07/X-08 partial; X-10 app-ahead (§6) |

**Journeys promised** (`journey.md`, 9 flows): first session; no-assignment; upload a chapter;
read-first; progress & doubts; spaced review; teacher first run; teacher add chapter; teacher
class ordering (segmented `By need / Most questions / Most words`, no rank numbers — note: this
control is anchored in `stitch-global.md` + journey but **not in the S4 anatomy spec itself**, and
no teacher toggle for the P2 student board is anchored to any teacher screen — design debt to fix
in the pack, not the app).

**Sign-off state:** REVIEW batches 7–9 Approved (feedback states, spaced review, upload screens);
batches 1–6 Pending (36 rows). The register's gate — all 93 frames Approved/Done, zero blockers,
design card matching D2–D8 — is **not met**. The Stitch design-system card is still stale (kokeshi
mic, no audio controls; `update_design_system` rejects the payload — O1).

---

## 5. Gap analysis — what must be built to match Stitch

Verdicts: **Have** = shipped and equivalent · **Partial** = exists, anatomy/data differs ·
**Missing** = design-only · **Decide** = needs an owner ruling before building.

| # | Capability | Stitch spec | App today | API today | Verdict | Effort |
|---|---|---|---|---|---|---|
| G1 | Spaced review SR1–SR3 + nothing-due | D23, framed (nothing-due unframed) | No route, no UI | No due state, no queue endpoint, no session-origin tag | **Missing** | L — needs per-question review state (next-due/interval derived from progress), due-queue endpoint (mix/subject/chapter scopes + counts), `LearningSession` kind/source tag, `/review` UI reusing recite shell, "Senpai recommended" in report/teacher lists, streak-day counting. No new pedagogy. |
| G2 | Doubts D1–D3 + teacher board S11 | Framed; grounding rules + 8 open questions (Appendix D) | No route/UI | No model/route/schema | **Missing** | L — doubts table, student CRUD, teacher board/answer/pin endpoints, grounded-answer generation (Senpai answers only from current question + model answer + key points + chapter source), helpful-vote storage. Blocked on Appendix D rulings (§9). |
| G3 | Progress P1 + class board P2 + teacher controls | Rules only, no anatomy spec, no routes | No route/UI | No aggregation endpoint (words-said, streak days); no board on/off flag | **Missing** | M — activity aggregation (days from session activity, words said from turns/progress), streak increment job (§G4), board-visibility flag on classroom, then UI. Design must first write P1/P2 anatomy. |
| G4 | Real streak + week strip | D11; hide number if unshipped | Renders `user.streak` → always 0 for real accounts; strip derives lit days from the count, not real days | `users.streak` never written by production code (seed only) | **Partial (data dishonest)** | S–M — increment on first completed/started session per IST day (needs an activity-day record or derived query), or hide until shipped. Decide which (§9). |
| G5 | L3 partial-feedback anatomy in app | Serif sentence strip (jade prefix, next words jade-underlined, remainder dashed), status + coverage lines, `Show the words` dock; **no idea chips, no `Next`** | "Points said" chips (`recitePresentation`); auto-advance on complete | Grading provides landed/missing chunk labels; D9 60/40 formula unverified (§3.3) | **Partial** | M — strip rendering from judged word sequence, coverage line, retire chips on child screen. Phase 3. |
| G6 | Square mic, six states (D6) | 88px rounded square; listening/checking/off/error/disabled glyphs | Round `mic-orb` with legacy classes; `.ink-mic*` checking/off CSS is dead | n/a | **Partial** | S–M — replace orb markup/CSS, wire checking (`thinking`) and error (mic failure) states. Phase 3. |
| G7 | L1 first-run primer as designed | Primer expanded inside first card, first-run only; home gold creates session; no second Start | Setup screen with Start button (label now `Start: Question 1 of N` per spec) | n/a | **Partial** | S — first-run detection (localStorage + server flag?), primer copy/states. Phase 3. |
| G8 | Zero-tap read-back → next (D22) vs L4 pack gold `Next` | D22: no `Next` required; L4/L4a/L4b frames show gold `Next question` | Auto-advances via reveal ack chain (no Next button) | Reveal ack protocol supports both | **Decide** | S once ruled. One ruling needed (§9); frames or register must yield. |
| G9 | Upload U2 reading + U3 check chrome | Skeleton reading states; per-question 44px mic dictating into the same field Edit types into; short-answer brick note | Spinner during extract; editable review list exists (comparison/key-points editors, remove, check-against-page) | Extract/import done (§3.3) | **Partial** | M — skeleton states, per-question mic (browser STT exists in `speech.ts`; QuestionEditPanel already dictates — reuse pattern), short-answer heuristic. Phase 5. |
| G10 | Report E1 anatomy | Pending-first; `You said` and `The answer` as separate never-merged blocks; `Words 7 of 10 · Key points 2 of 3 · 69%` per partial row | Landed/To-practise chips; learn-links dropped in rebase (main had `/learn?q=` chips — restore) | Session detail has progress + turns; per-question "you said" text needs confirming from turns | **Partial** | M. Phase 6. Note Appendix D Q7: per-row audio playback opt-in undecided (app already plays `mix` segments). |
| G11 | Auth A1 single-column | A1 anatomy (no demo account, no install banner on sign-in) | Functional two-column-ish layout; demo accounts dev-only | Done | **Partial** | S — layout/copy pass. Phase 6. |
| G12 | Account X-05 completeness | Definition list + microphone permission row + Install row + quiet Sign out + **Delete my account** behind confirm | Popover: language switcher, Install, Sign out. No mic row, no delete | No delete-account endpoint; no mic-permission surface data | **Partial** | S–M — mic row (client-known), delete endpoint + data-erasure semantics (teacher keeps class record per spec). Phase 6. |
| G13 | Token/type migration O5 | D3 palette, D4 type (Crimson Pro/Nunito) | `--lamp-*` legacy tokens in `learn.css`; legacy `--cream/--teal/--amber/--coral` in `styles.css` (5,429 lines); ink skins layered on top | n/a | **Partial** | M — token remap, then CSS consolidation. Phase 2. |
| G14 | Paper ruling in app (D5) | One `.055` rule every 28px | Frames have it (93/93); app `.055` landed in student ink skin — verify all surfaces | n/a | **Partial** | S — audit per surface during Phase 2/3. |
| G15 | Brand bar + account on remaining top-level frames (D21) | 56px bar everywhere top-level; recite/sign-in/join/loading exempt | App header exists; canvas recount: bar 31/93, account 23/93 | n/a | **Partial (canvas)** | S per frame (patch actor). Remaining frames list in DECISIONS §6. |
| G16 | SR1 nothing-due frame | Designed in spec text, unframed | n/a | n/a | **Missing (canvas)** | S — needs Stitch composer creation (Phase 1b). |
| G17 | Poem variants (stanza strip/read-back, `Next stanza`) | Spec text only; "proposed — confirm before building" | No poem handling found | No stanza model | **Decide** | Unknown until confirmed. Not pilot-critical unless poems are in scope. |
| G18 | Offline X-07 / loading X-08 systematic states | Cached chapter readable offline; skeleton-in-real-layout, 12 s → retry | SW caches shell only; in-memory API cache (not persisted); Home/Learn skeleton partial | n/a | **Partial** | M — persist study payload (account-safe storage), systematic skeleton pass. Lower priority than G1–G10. |
| G19 | Design-system card refresh (O1/D20) | Card must mirror D2–D8 | n/a | n/a | **Missing (canvas ops)** | S in Stitch UI; MCP rejects the update payload today. |
| G20 | Hinglish Learn prompt + report learn-links (rebase restorations) | Main-side behaviour | Lost in rebase conflict resolution: `prompt_hinglish` branch missing in Learn; `/learn?q=` chips missing in Report | API provides both | **Regression — fix** | S. Do before marking PR #16 ready. |
| G21 | `current_question_index` on home payload | Home `Continue: Question N of M` exact label (H1) | Plain `Continue` (position unknown since PR #15 slimmed the payload) | Column exists on the session row; serializer dropped it to save queries it never cost | **Partial** | XS — add the int to `HomeRecentSession` schema + serializer + TS type. Zero extra queries. |

Also unverified end-to-end: the rebased hybrid `RecitePage` has never run a live session against a
real backend in this branch state. Unit tests pass (96/96), but one live smoke (all-correct chime →
partial strip → completion hold) is a Phase 7 gate item, not optional.

---

## 6. Where Stitch is behind the app (app ahead — keep, design later or never)

| Capability | App/API reality | Design state |
|---|---|---|
| Teacher **edit-by-instruction** (propose/apply, fingerprint, override gating, full audit snapshots) | `QuestionEditPanel.tsx` + `teacher_edits.py`, 31 backend tests + panel tests | No screen in either pack. Highest-value teacher feature we own that design doesn't know about. |
| **PWA install** + service worker | Manifest, install states (native prompt / iOS instructions / snooze), offline shell | X-10 noted as existing with **no frame/spec**; install row is in X-05 only. |
| **Observability + cost ledger** | Request-ids, server-timing, RUM beacons, per-session ₹ cost snapshots, health/config probes | Correctly invisible; no design surface needed. |
| **Browser-provider text mode** inside the voice socket | Full loop over transcripts when no keys | D22 assumes voice; L5 typed covers part. Worth one design note, not screens. |
| **Cached-speech compiler** (prewarm, word marks, clip reuse) | Daily job + LRU serving + inline word-sliced audio endpoint | Invisible infrastructure; the `/word` endpoint has no screen (and needs the auth fix in §3.3). |
| **Pedagogy depth**: traps, slot correction, pause nudges, assistance budget, comparison corrections | Deterministic + 1 bounded LLM channel, ~340 backend tests | Frames show feedback *states* only; behaviour is ours and ahead. |
| Teacher session extras | 1×/1.5×/2× speeds (spec: 1/1.25/1.5 — trivial diff), pause markers in transcript | S10 spec covers player + transcript; speeds differ by one notch. |
| Assignment edit endpoint, add-student-by-email, rotate/revoke invite | Backend shipped (`PATCH assignments`, classrooms router) | S4/S8 cover assign/create; edit-assignment has no screen and no UI caller (dead frontend export). |

## 7. Where the repo has extra functionality Stitch never asked for

Product-visible extras (surface, not just API):

- **XP — computed, stored, exposed, not rendered.** `xp_earned = 10 × completed` is written to
  `learning_sessions` and `users.xp`, returned in `/me`, session detail, home recent sessions,
  teacher cards, and the WS `summary` event (`completion.py:63`). The UI never displays it, so
  children see no XP today — but D10 bans it, payloads carry it, and any future screen can leak it
  by accident. **Decide: eradicate server-side or formally amend D10 to "internal only."** (The
  design pack itself says "XP (internal only)" is deferred-not-banned in one place and banned in
  D10 — the register wins, so eradication is the consistent reading.)
- **Transcript twice:** inline conversation log *and* a modal sheet over the same array in
  RecitePage. D22 allows one history surface. The modal pre-empts nothing functionally, but it's
  the known drift the L3 frame rebuild removed on canvas; app should follow.
- **`ChapterModes` Read/Practice tabs mounted only on Recite setup** (with sibling prefetch), never
  on Learn — the design integrates read/recite differently (R1 ↔ L1 loop). Harmless, but it's an
  IA the frames don't show.
- **Dev demo accounts** on the login page (stripped from prod builds). Fine for demos; the A1 spec
  says no demo account on the real screen — Phase 6 keeps them dev-only or removes.
- **Config/health surfaces** (`/api/config`, `ConfigNotice` banner, `?debug=perf`) — ops tooling,
  invisible to children. Keep.
- **Superseded Lamp & Leaf prototype** still served at `/design/**` from `app/public/design/`.
  Unlinked, SW-bypassed, but shipped. Delete or move out of `public/` when convenient.
- **Backend-only capabilities with no UI:** assignment PATCH, `GET /api/classes/mine`, dormant
  semantic coverage grader (`coverage.py`, feature-flagged off, no caller), session artifacts/
  cost ledger, enrichment CLI. These are options, not debt — except the dormant grader, which
  should be deleted or wired deliberately (Phase 3 decision alongside D9 verification).

## 8. Recommended order of build (parity roadmap)

Aligned with `.opencode/todo.md` phases; effort includes tests.

1. **Phase 1b (S)** — SR1 nothing-due frame via Stitch composer. Canvas only.
2. **Phase 2 (M)** — O5 token/type migration (`--lamp-*` → D3/D4), paper-ruling audit (G13/G14).
3. **Phase 3 (M)** — Recite core parity: L3 sentence strip + coverage line (G5, after D9
   verification), square mic six states (G6), L1 primer (G7), D22-vs-Next ruling (G8), dormant
   grader decision, week-strip real days or hide (G4 decision). `RecitePage.tsx` edits must stay
   line-neutral vs the clarity baseline (currently 2,352 lines, baseline ratchet PASS).
4. **Phase 4 (L)** — Spaced review end-to-end (G1): review-state model + due endpoint + session
   tag + `/review` UI + SR3 labels + "Senpai recommended" surfaces.
5. **Phase 5 (M)** — Upload parity (G9): U2 skeletons, U3/S6 per-question dictation.
6. **Phase 6 (L)** — Auth A1 (G11), account X-05 + delete (G12), report E1 anatomy (G10),
   doubts backend + UI (G2, after Appendix D rulings), progress/board (G3, after P1/P2 anatomy),
   brand-bar canvas remainder (G15).
7. **Phase 7 (S)** — Rebase done (PR #15 in). Remaining: restore G20/G21, live-session smoke,
   mark PR #16 ready. XP eradication (§7) rides along here or Phase 6 — it's an afternoon either
   way; the decision is the work.

**Cheap wins worth doing before demo regardless of phase:** G20 (two restorations), G21 (one int),
G4-hide-or-fix (stop showing a fake 0 streak), `/api/voice/word` visibility gate.

## 9. Open decisions needing an owner ruling

From `DECISIONS.md` §7, student-pack Appendix D, and this audit:

1. **O1** Stitch design card: replace vs update-in-place (MCP currently rejects updates).
2. **O2** Placement/level-check flows: design or drop?
3. **O3** Checking/error mic frames: generate, or CSS-only definition suffices?
4. **O4** Keep the teacher-gated participation board (P2)? (Frames + D10 keep it; optional.)
5. **O6** Three different six-question sample sets across editor/Answers/report — unify content?
6. **D22 vs L4:** does the gold `Next question` on L4/L4a/L4b frames survive, or does zero-tap
   auto-advance win and the frames change? (G8)
7. **Streak:** ship the increment + activity API now (G4), or hide the number/strip until it
   exists? Spec says hide-if-unshipped; app currently shows 0.
8. **XP:** eradicate server-side (consistent with D10) or amend register to internal-only?
9. **Doubts Appendix D (8 questions):** grounding-refusal threshold; save-only-on-Save semantics;
   where helpful-votes live and whether "Not really" auto-escalates; "Ask something else" confirmed
   non-thread; teacher answer replacing vs sitting beside a Senpai answer; weekend counting;
   per-row report audio opt-in; poem read-back confirmation. G2 cannot be sized precisely until
   1–5 are answered.
10. **Poems (G17):** are stanza recitation/read-back in pilot scope? Both packs say "confirm before
    building."
11. **Colour audit residuals:** partial-fill text contrast fixes landed in app preview only;
    Stitch frames + screen pack still need the same change (REVIEW §contrast, 12 Dec).
12. **REVIEW sign-off:** Batches 1–6 Pending is a gate on calling the design done, independent of
    app build order. Batch 2 (recite core) is the recommended first pass.

## 10. Risks and structural notes

- **Hybrid recite risk:** the rebased `RecitePage` passed all unit tests but has not run live;
  the mic-disabled regression (fixed during rebase) proved our branch had no behavioural tests on
  those paths. New Phase 3 work should add tests as it goes, not after.
- **Dual i18n:** `useUiCopy` (app language, 7 words) vs `recitationCopy` (chapter language, full
  chrome). Home/Learn/Report currently hardcode English. Pick one home for strings in Phase 6;
  Hinglish *chrome* fallback to English should be a deliberate line in that decision.
- **CSS stratigraphy:** 9 global stylesheets; `styles.css` alone is 5,429 lines with proven dead
  selectors (`.home-page`, `.exam-layout`, `.summary-card`, …). O5 migration is the moment to
  consolidate, not before.
- **Session resume semantics** rely on server-side reuse, not the `?session=` link the UI
  generates. Works today; fragile if `POST /api/sessions` semantics change. Phase 3 should either
  consume the parameter or stop emitting it.
- **Upload trust boundary:** `/api/voice/word` lacks the visibility check the study route has;
  `/api/client-metrics` is unauthenticated by design (log-only, rate-limited). Both are pilot-
  acceptable; neither should survive contact with real users unchanged.

## Appendix — evidence base

- Frontend: routes `app/src/App.tsx:109-225`; pages `app/src/pages/`; copy systems
  `app/src/lib/navigation.ts` vs `recitationCopy.ts:730-734`; dead exports
  `api/classrooms.ts:10,95`.
- Backend: routers `api/app/routers/` (materials routes `:266,287,398`); XP
  `tutor/pedagogy/completion.py:63`; streak never written (grep `\.streak\s*=` → 0 hits outside
  seed); spaced/doubt greps → only a whitespace variable and one comment; `provider.error` → 0
  backend hits.
- Design: `DECISIONS.md` D1–D23 (§3), gaps §6, opens §7; `screen-map.md` inventory;
  `student-screens.md` (SR §1133+, L3 §770, Appendix D §1701+); `teacher-screens.md` (S4–S12);
  `journey.md` (9 flows); `REVIEW.md` batch ledger + 12 Dec contrast audit.
- Counts re-verified 13 Dec 2026: canvas 93 frames (fresh downloads), brand bar 31/93, account
  23/93, exactly one `.055` ruling on 93/93.
