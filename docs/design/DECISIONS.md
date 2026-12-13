# Design decisions

Status: **locked register**, 12 December 2026. Branch: `design/foundation`.

This is the decision register for MySenpai's interface. It records what is decided, what is
superseded, what is still open, and the gates a screen must pass. When another document disagrees
with a decision here, **this register wins for that decision**; the detailed spec still owns the
implementation detail.

## 1. How to use it

1. Read this register before any UI/UX work.
2. Read the detailed spec for the surface you are changing (`stitch-global.md`, then
   `student-screens.md` or `teacher-screens.md`).
3. Run the pass/fail gates in §5 before calling the work done.
4. Treat `docs/design/research/` as evidence, never as authority.
5. If a decision is missing, add an **Open** row. Do not invent a rule in a screen.

## 2. Source map — which document owns what

| Rank | Document | Owns | Status |
|---|---|---|---|
| 1 | `docs/design/DECISIONS.md` (this file) | What is decided, superseded, open, and the pass/fail gates | **Canonical** |
| 2 | `docs/design/stitch/stitch-global.md` | Tokens, components, cross-surface rules, the global prompt | **Canonical after the corrections in §4** |
| 3 | `docs/design/stitch/student-screens.md`, `teacher-screens.md` | Per-screen anatomy and copy | **Canonical after the corrections in §4** |
| 4 | `docs/design/stitch/screen-map.md` | Screen inventory and coverage | **Canonical after the count fix** |
| 5 | `docs/design/foundation-brief.md` | Why Marigold & Ink was chosen; palette rationale | **Canonical rationale**, not a spec |
| 6 | Stitch project + design system | The 95 frames and the generated DESIGN.md card | **Implementation**; the card is stale (§4) |
| 7 | `docs/design/research/*` | Evidence, prototypes, rejected directions | **Research only** |
| 8 | `.opencode/skills/interface-craft/*` | Craft principles, anti-slop, audit method | **Principles only**; its palette/name are superseded |
| 9 | `AGENTS.md` | Process and the definition of done | **Process**; it points here for design |
| 10 | `research/duolingo/REQUIRED.md` | Duolingo reference scope | **Research only**; the contract wins |

## 3. Locked decisions

| ID | Decision | Status | Authority / evidence | Pass test |
|---|---|---|---|---|
| D1 | **Product frame**: teacher-led oral recitation; grades 1–10, any board; Hinglish speech, written answers in the target language without fillers. | Locked | Product brief | A screen serves one recitation action, not a dashboard. |
| D2 | **Name and mark**: **Marigold & Ink**. The mark is the **flame** — main's gold-flame asset on ink (`app/public/favicon.svg`, `BrandMark`, `app/public/mark.svg`) — and the same flame is the streak glyph (D11). (Amends the 11–12 Dec sprout ruling at owner request, 13 Dec 2026.) Retire Lamp & Leaf, the diya, the Daily Leaf, and Tara. | Locked | `foundation-brief.md`; product owner, 11 Dec 2026; 12 Dec 2026 | No old name or metaphor appears in a screen, spec, or prompt; the flame asset is the brand everywhere it appears (header, auth, join, favicon, PWA icons). |
| D3 | **Palette**: paper `#F6EFDF`, paper-deep `#EFE5D2`, surface `#FFFDF7`, ink `#1C1B18`, ink-soft `#3E3A33`, muted `#5E5A50`, action `#F2B134`, action-text `#7A4E00`, progress `#2F6B4F`, partial `#C98A00`, error `#B3402E`, line `rgba(28,27,24,.14)`, brick-deep `#8C2F21`. | Locked | `stitch-global.md` §2.1; `square-mic.html` | Only these values; marigold is a fill, never text, border, icon, tint, or glow. |
| D4 | **Type**: Crimson Pro for headings, questions, and numbers; Nunito for body, labels, and controls. Sentence case. | Locked for the Stitch reference | `stitch-global.md` §2.3; Stitch screens | No third family; no serif body; no uppercase section labels except a named stamp. |
| D5 | **Paper ruling**: exactly one 1px rule at `rgba(28,27,24,.03)` every 28px (softened from .055 at owner request, 13 Dec 2026), offset 18px from the top, fixed to the viewport. No grain, margin rule, second strength, or clear masks. | Locked | `stitch-global.md` §2.6; `paper-surface.md` decision box | 95/95 frames have one `paper-ruling`; zero `paper-ruling-strong`, zero `paper-clear`. |
| D6 | **Mic control**: 88px rounded square, 20px radius, 34px glyph on mobile; 72px / 16px / 28px in the desktop dock. Six states: idle, listening (20px stop square, brick `#B3402E` fill, `#8C2F21` ledge), checking (static three-dot indicator), mic off (paper-deep, muted mic, 3px brick slash), error (2px brick ring), disabled (45% opacity, no ledge). | Locked | `stitch-global.md` §2.16; `square-mic.html` | The control is square, never a pill or orb; no mascot; no marigold; no button pulse. |
| D7 | **Audio controls**: sound toggle 44×44, 8px radius, 20px `volume-2`/`volume-x`, 2px focus ring at 2px; inline replay 44px minimum, 20px `volume-2` or `play` plus 14px/600 ink label; a screen whose single job is playback may use the marigold primary with a `play` icon. Inline voice input inside a composer is 44×44 / 13px / 20px. | Locked | `square-mic.html`; `feedback-motion.html`; live screens | Every replay has an icon; no text-only replay; the 56px floor applies to the recitation mic, not the composer input. |
| D8 | **One primary action per view**. A second same-weight action is a quiet button or a text link. Never link the same destination twice above the fold. | Locked | `stitch-global.md` §2.2 | Count marigold primaries: exactly one, or zero on a read-only/state screen. |
| D9 | **Grading**: ordered exact words plus key points, weighted **60/40**. `coverage = .6 × word_score + .4 × key_score`. Complete requires 100% of required words in order. 100% jade, 50–99% mustard, 0–49% brick. | Locked | `stitch-global.md` §2.15 | The rail and feedback use the three status bands; no invented score. |
| D10 | **Coverage display**: a coverage percentage is allowed wherever it describes words covered — beside the numbered rail, on the feedback line (`69% · One more pass`), on completion, and in the report. It is never a grade or score. XP is allowed for children as recitation points: 10 XP on a question's first completion, 5 XP on a repeat completion, and proportional partial XP up to 5 for an incomplete-but-landed question; shown on home, the report, and the account. No percentile, rank, league, or podium for children — XP carries no rank. A teacher-gated participation board is off by default, alphabetical, with no rank numbers or counts. | Locked | `stitch-global.md` §2.14, §2.17; product decision “refuse the ledger”; product owner, 13 Dec 2026 (XP allowed at the tiers above) | No `Top 25%`, no percentile, rank, league, or ranked podium, and no “you scored N%”; coverage percentages and XP at the tiers above are allowed; the teacher board, when on, is alphabetical with no rank numbers or counts. |
| D11 | **Streak**: a 16px Lucide `Flame` outline, ink, beside a serif count and “weeks in a row”. Week strip counts days; weekends are rest. Tracking is shipped via `activity_days.local_date` (app timezone, `Asia/Kolkata` default; source table in `student-screens.md` S6). No loss framing, freeze, repair, countdown, or reset to zero. | Locked | `stitch-global.md` §2.9, §2.17 | Flame is a glyph, never a character; no red loss copy. |
| D12 | **Mascot**: the kokeshi is archived, never a screen element, never the mic. “Senpai” is the tutor's voice, not a character. | Locked | `stitch-global.md` §2.16; product owner | Zero kokeshi/Senpai Companion elements in the 95 frames. |
| D13 | **Feedback**: positive only. Correct answer shows a verdict sheet with a jade tick, the corrected sentence, one gold Continue, and a quiet replay. Completion holds the summary, fills the rail once, and settles. No confetti, no negative sound. Chime is gesture-gated and muteable; reduced motion keeps the final state. The correct cue is C5–G5 (450ms) and fires only after the recorder closes; the completion cue is C5–E5–G5 (720ms) and is the accepted “fanfare”. Both are synthesised, never a sample, and one cue plays at a time. | Locked | `feedback-motion.md`; `feedback-motion.html` | A correct/completion state has one gold action; no negative audio. |
| D14 | **States**: loading, empty, error, disabled, focus, offline are designed. 320px, 200% text, reduced motion, muted audio, and slow 3G are stress-tested. Minimum 44px targets. Focus is a 2px ink ring at 2px offset. | Locked | `stitch-global.md` §2.12 | Every interactive control is focus-visible; no hover-only action; no overflow at 320. |
| D15 | **Inventory**: 95 Stitch frames — 47 mobile, 48 desktop — on one canvas with one design-system card. | Locked | `list.json`; `project-now.json` | Counts match; no orphan canvases or duplicate design cards. |
| D16 | **Duolingo research**: the required set is 18 mobile + 14 web flows. Leaderboard, profile, and achievements are **reference only**, not build targets; the product bans child rank and leagues. XP is allowed for children as recitation points per D10. (Amended at owner request, 13 Dec 2026: a teacher-only class leaderboard ordered by XP may show on the teacher class page; child-facing rank, leagues and percentiles remain banned.) Video call and roleplay are mobile-only evidence. | Locked | `REQUIRED.md`; this register | A screen never introduces a league, rank, or podium because a reference flow had one; XP appears only at the D10 recitation-point tiers. |
| D17 | **Accessibility**: WCAG AA contrast, semantic headings, labelled controls, visible focus, 44px targets, reduced motion, and no colour-only meaning. | Locked | `AGENTS.md`; `stitch-global.md` §2.12 | Run the audit before calling a screen done. |
| D18 | **Copy**: Indian classroom English, sentence case, plain and specific, no praise, no filler, no exclamation marks, no emoji. | Locked | `stitch-global.md` §2.3, §2.13 | No “Great job”, no “Awesome”, no emoji in copy or alt text. |
| D19 | **Light only**: the paper stays warm; there is no dark mode in this scope. A night reading mode may dim the ground later but must keep the same accent roles. | Locked | `foundation-brief.md`; `stitch-global.md` | No black/blue second brand. |
| D20 | **Design system**: the Stitch DESIGN.md card must mirror D2–D8. The live card is stale (§4); the screens are the current implementation. | Locked decision, **open operation** | This register; `audit-design-system.md` | A newly generated screen from the system must produce the square mic and the audio controls. |
| D21 | **Chrome and mark**: every top-level screen opens with a 56px sticky brand bar — surface fill, 1px hairline under, the 36px **flame app mark** at left with the **MySenpai** wordmark and sub “Learn by saying it out loud” beside it (main's navbar lockup; owner request, 13 Dec 2026, amends the mark-only ruling), the account control at right when the page already has one. The lockup is the home control. The recitation focus bar keeps no logo, and no page carries two bars. The mark is temporary until the identity is finalised. | Locked layout, **temporary mark** | `student-screens.md` §1; `stitch-global.md` §2.4; product owner, 12 Dec 2026 | The wordmark appears only in the brand-bar lockup; no page carries two bars; no logo while reciting; the mark returns home from every top-level screen. |
| D22 | **Voice-first interaction**: one live session, rendered as states, not routes. The happy path needs no taps — the child speaks, the tutor reads the model answer, the read-back lands, the next question follows. Every control is a recovery path (mic failure, missed audio, stuck answer) and has a spoken equivalent; no button is the only route forward. One history surface, never inside the question card. Completion holds until the child leaves. | Locked | Product owner, 12 Dec 2026; D1, D13; prod `RecitePage` | Six questions can be completed without touching the screen; the transcript appears once; no `Next` is required to advance. |
| D23 | **Spaced review**: Senpai brings due questions back for a short spoken session (about 5 or 10 minutes), whether or not a chapter is assigned. The child picks the scope — mix everything, by subject, or by chapter — then speaks the same recitation loop; the session runs in the L2 shell (SR2) and completes like L7 (SR3). It counts exactly like any other session: questions practised, words said, and an activity day toward the weekly streak (D11). Sessions are tagged “Senpai recommended” wherever they are listed, and the teacher sees them with the student's other sessions. Review earns no XP (the D10 tiers apply to chapter recitation); no rank, percentile, or loss copy for missed days. | Locked | Product owner, 12 Dec 2026; D10, D11, D22 | SR1 offers mix, subject, and chapter scopes with one gold start and a designed nothing-due state; SR2 is the L2 shell with review labels and no gold; SR3 holds with `See my summary`; teacher session lists show the “Senpai recommended” tag. |
| D24 | **13 Dec 2026 owner rulings (R2/R4/R5; R1 is a D21 bug fix):** (R2, amends D21's auth treatment and A1) at ≥1024px, `/login` and `/signup` use a split layout — left story panel (brand lockup top-left — 44px flame in a rounded tile with the MySenpai wordmark beside it, matching the form column's lockup below 1024px; owner correction 13 Dec 2026, superseding the mark-only wording; heading “Practise out loud, one question at a time.”; body “Your teacher sets the chapter. Senpai asks each question aloud, listens, and helps you finish the answer. You can type instead.”) beside the existing 380px form column with one gold action; below 1024px the single-column form-first layout stands. (R4) Student home canonical route is `/home`; `/` redirects students to `/home`; teacher `/` → `/teacher` unchanged. (R5, supersedes the L1 desktop centred card for the setup face) the recite setup face spans the full 1120px desktop container; its start card is a row — primer text left (flexible, max ~520px), one gold button single-line (`nowrap`, min-width 280px, never squashed mid-row) at right, mic note below the row. R1 (brand bar spreading mark-left/account-right within the capped 1440px measure — widened from 1180px at owner request, 13 Dec 2026, so desktop cards use the available width) honours D21 as drawn; no decision change beyond the measure. | Locked | Product owner, 13 Dec 2026 (R1–R5); D21; `student-screens.md` A1/H1/L1 | At ≥1024px auth shows panel + form with exactly one gold and the brand lockup (never mark-only), and stacks form-first below 1024px; students land on `/home` from `/`; desktop setup spans 1120px with a single-line gold; every top-level brand bar spreads within 1440px. |
| D25 | **13 Dec 2026 owner rulings (post-D24): minimal recite card, stop-&-check tap, upload measure.** (1) The L3 card holds only the question, the child's live uttered transcript, and the mic dock; the model sentence strip, the “N of M words / Next: …” line, the coverage line and the points-said count are removed from the in-session card — what landed and what comes next are spoken by the tutor only (the model answer still appears in the L4 reveal/read-back). Below the card sits ONE small (~128px) always-visible scrollable transcript box (tutor lines + prior student attempts, auto-scrolling); the desktop side history and the transcript sheet are deleted (D22 one history surface). The continuation wire still flows server→client but is no longer rendered. (2) Tapping the square mic while Listening = **stop & check**: submits what was heard now (browser `recognition.stop()`; pipecat silence burst → VAD stop → pending flush); a nothing-heard tap closes the mic to idle. Ending the session stays on the topbar close → leave sheet path. (3) Upload U1 desktop measure enforced in code (spec already said so): 720px column, drop zone `width:100%` (240px tall, centred content ≥1024px), disabled primary quiet with a visible reason line, never faded gold. | Locked | Product owner, 13 Dec 2026; D6, D22; `student-screens.md` L3/U1 | L3 card shows no strip/count/coverage lines and the transcript box below the card scrolls; a listening tap submits in both voice modes (pipecat burst harness-uncovered — live smoke owed); upload desktop measures 720px with a full-width drop zone. |
| D26 | **13 Dec 2026 owner rulings (post-D25 session feedback): compact state pill, red pause/play.** (1) The listening/speaking dock presentation is a compact pill (animated equaliser bars plus label, ~172×56) instead of the full-size brick square with a stop glyph — at rest the dock stays the rounded-square mic at 72px. Tap semantics unchanged: a listening tap is still stop & check (D25), a speaking tap still interrupts. (2) The focus bar gains the one red session control: a 44px brick Pause/Play button toggling a client-side pause (tutor audio stopped and dropped, capture stopped without grading, auto-listen gated; socket, question and transcript held). While paused the dock is replaced by a paused panel (gold Resume, quiet End) and the typed controls hide. End session keeps its leave-sheet confirm and now carries a Power icon; the stop-square glyph is retired from both controls because it read as the pause/stop affordance it was not. | Locked | Product owner, 13 Dec 2026; supersedes D25(2) presentation and D6 listening glyph; D21, D22 | Dock pill shows bars + label in listening/speaking (unit-tested); the red topbar button toggles Pause/Resume with pressed state; the paused panel replaces the dock; pipecat stop-&-check remains live-unproven. |
| D27 | **13 Dec 2026 owner correction to D26 placement: End is the red topbar button; pause/play sits in the dock.** The focus bar's one red control is **End session** (brick fill, Power icon + label, still opening the leave sheet) so the way out is unmistakable. Pause/Play moves off the topbar into the dock, in the spot the old full-size brick listening square occupied: a brick square beside the mic square/pill, toggling the same client-side pause as D26 (paused panel unchanged). No additional topbar button. | Locked | Product owner, 13 Dec 2026; supersedes D26(2) placement; D26(1) pill unchanged | Topbar End button computes brick with no pause toggle present (unit-tested); dock pause button toggles Pause/Resume with pressed state; paused panel unchanged. |

## 4. Superseded and stale

| Document / artifact | What is stale | Replacement |
|---|---|---|
| `AGENTS.md` §Design authority | Says **Lamp & Leaf**, diya, Daily Leaf, `--lamp-*`, `#f3ebdc` | D2–D5; point to this register |
| `.opencode/skills/interface-craft/SKILL.md` + `references/mysenpai.md` | Lamp & Leaf constitution, diya, Tara, old palette | Craft principles only; direction is D2–D5 |
| `stitch-global.md` §2.5 | `pill` includes “the mic button” | Pill is chips, progress circles, avatar only |
| `stitch-global.md` §3 global prompt | “Senpai companion is the one authored blob”; “waveform … same orb”; “Senpai speaking jade ring” | No character; six-state square mic; waveform in the status line |
| `stitch-global.md` §7 | “Senpai is the one authored companion” | “Senpai is the tutor's voice; there is no character” |
| `stitch-global.md` §2.17 | Percentile line on My Progress | D10: no percentile for children |
| “MySenpai” set as type on sign-in and in the teacher bar | Wordmark only in the brand-bar lockup | D21 as amended 13 Dec 2026 (owner request): main's navbar lockup |
| `student-screens.md` | 72px orb, five-bar waveform, 1.5px hairline, “remove the orb when off” | D6: 88/20 square, six states |
| `screen-map.md` | “38 unique frames” | 95 frames (47 mobile, 48 desktop) |
| `paper-surface.md` body | Grain, margin rule, `.clear` masks, 0.085, “Ship b” | D5: one `.055` rule; body is research |
| `docs/design/research/duolingo-analysis.md` | “The Daily Leaf”, “Tara's voice”, Lamp & Leaf | Research record; D2 naming |
| `docs/design/research/senpai-*`, `mascot-mechanics.md` | Mascot as a product element | Archived; D12 |
| Stitch design system `designMd` | Kokeshi mic, seven mascot states, no audio, no ruling | D6–D7; replace the card |
| `REQUIRED.md` | Leaderboard/profile/achievements described as “building now” | Reference only; D16 |
| `student-screens.md` A1 desktop | “No marketing panel beside it, no split screen” (centred 380px column only) | D24/R2: ≥1024px split — left story panel + 380px form column; mobile single column unchanged |
| `student-screens.md` L1 desktop | “A 560px card centred” for the setup face | D24/R5: full 1120px container, start-card row (text left, single-line gold right, mic note below); primer copy unchanged |
| `student-screens.md` L3 strip anatomy + transcript sheet/side history | Sentence strip, “N of M words”, coverage line and points-said inside the card; history in a sheet modal / desktop side column | D25: card = question + live student transcript + mic only; feedback voice-only; one small scrollable transcript box below the card |
| `student-screens.md` L2/L3 dock + focus bar | 88px brick square with stop glyph while listening; quiet stop-square End button, no pause control | D26: bars+label status pill (tap = stop & check), red 44px Pause/Play on the focus bar, Power-icon End with leave-sheet confirm |
| `student-screens.md` L2/L3 dock + focus bar (D26 placement) | Red Pause/Play added as a new topbar button; End quiet beside it | D27: End session is the red topbar button; Pause/Play sits in the dock where the old brick square was — no additional topbar button |

## 5. Pass/fail gates

A screen passes only when all eleven are true.

1. **Token gate** — only D3 values; no raw hex outside the set; marigold is a fill.
2. **Action gate** — one gold primary, or zero on a read-only/state screen; no duplicate links.
3. **Mic gate** — D6 geometry, state, glyph, and label; never a pill, orb, or mascot.
4. **Audio gate** — D7 sound toggle or inline replay; every replay has an icon; no text-only replay.
5. **Paper gate** — one `.03` ruling at 28px/18px, visible on every paper screen; no second strength, grain, or clear masks.
6. **Copy gate** — D10 and D18; no aggregate child percentage, rank, percentile, praise, or emoji.
7. **State gate** — D14; loading, empty, error, disabled, focus, offline where they apply.
8. **Mascot gate** — D12; zero kokeshi/Senpai Companion elements.
9. **Accessibility gate** — D17; 44px targets, focus ring, contrast, 320px, 200% text, reduced motion.
10. **Inventory gate** — the frame is in the 93 and the design system card matches D2–D8.
11. **Chrome gate** — D21/D24; top-level screens carry the 56px brand bar spreading mark-left/account-right within the capped 1440px measure, focus screens carry no logo, auth desktop shows the D24 story panel beside the form column (the auth brand lockup, never a brand bar), and the auth lockup is the only wordmark besides the brand bar's, and no screen shows two bars.

## 6. Known implementation gaps (12 Dec 2026)

| Gap | Where | Action |
|---|---|---|
| Stitch design-system card is stale: it still describes the kokeshi mic and has no audio controls. | Stitch project `7293747258423088128`, card `node_17470088254566006005` | O1: replace the card from `design-md-new.md` in the UI; do not apply the old card to screens. |
| “Top 25% of speakers” was a percentile. | `my-progress` mobile/desktop | **Fixed**: line removed; both frames verified on canvas 12 Dec 2026 (plain words-spoken line remains). |
| Top-three podium with 22/24/18 questions was a rank. | `class-board` mobile/desktop | **Fixed**: podium removed; alphabetical “Everyone who practised this week” list verified on canvas 12 Dec 2026. |
| Desktop primer had no mic illustration. | `first-run-mic-primer-desktop` | **Fixed** 12 Dec 2026; 88/20/34 illustration + caption now live. |
| Model-answer desktop had an empty `senpai-speaking` slot and a dangling label. | `question-3-of-6-model-answer-desktop` | **Fixed** 12 Dec 2026; a volume icon + “Senpai is reading” status. |
| `REQUIRED.md` lists leaderboard, profile, and achievements as “building now”. | `research/duolingo-required` | Mark reference-only; the contract bans child rank and leagues (XP allowed per D10). |
| App code still carries `--lamp-*` and the old type stack. | `app/src/learn.css` | O5: migrate to D3/D4; do not copy its values into new work. |
| `question-3-of-6-partial-feedback` showed a three-turn `Senpai / You / Senpai` exchange inside the question card and no sentence strip. | Stitch frames | **Fixed** 12 Dec 2026: rebuilt mobile + desktop to L3 — serif sentence strip (jade prefix, next words jade-underlined, remainder dashed), status and coverage lines, `Show the words` dock. The inline exchange is gone; D22's one history surface holds. |
| Reading and check-answers states were spec-only, and the S6 voice row was a disabled mic. | Upload frames (U2, U3, S6 reading) | **Fixed** 12 Dec 2026: framed mobile + desktop; review screens carry a 44px mic per question (say it or type it). |
| Chrome coverage is uneven: a 12 Dec 2026 recount finds the 56px brand bar on 31 of 93 frames and an account control on 23. `doubts-board` gained its account control 12 Dec 2026. | Stitch frames | Add the bar + account to the remaining top-level frames; keep recitation, sign-in, join, and loading exempt. |
| App-ahead capabilities had no screen or spec: teacher edit-by-instruction, PWA install, text-only browser sessions. | Packs + canvas | **Spec'd 13 Dec 2026** (`teacher-screens.md` S7 state; `stitch-global.md` X-10/X-11). Edit-by-instruction framed mobile+desktop same day (95 frames, REVIEW Batch 10); install and text-mode are spec-only states inside existing frames. S10 speed chips aligned to the app (1×/1.5×/2×); S4 assignment-edit noted (endpoint exists, UI pending). |

## 7. Open decisions

| ID | Question | Why it is open | Owner |
|---|---|---|---|
| O1 | Replace the Stitch design system card, or update it in place? | `update_design_system` cannot replace components or express Crimson Pro; the replacement route creates a second card and there is no delete tool. | Product owner + design |
| O2 | Add placement/level-check flows? | The mobile Duolingo library has none; only web `004`–`006`. | Product owner |
| O3 | Add checking and error mic frames? | The CSS and the component define them; no live frame shows them. | Design |
| O4 | Keep the teacher-gated participation board? | It is currently in the frames and §2.17; D10 keeps it, but it is optional and teacher-enabled. | Product owner |
| O5 | Move the app's `--lamp-*` tokens and type stack to Marigold & Ink? | The Stitch reference is migrated; the app code is not. | Engineering |
| O6 | Fix the three different six-question sample sets? | The editor, The Answers, and the report use different questions. | Content |

## 8. The one-paragraph version

Marigold & Ink, the flame mark (main's asset), shared with the streak glyph, no mascot. Cream paper with one faint rule, ink text, marigold for the
single action, jade for progress, brick for recording and error. Crimson Pro for the tutor's voice
and the numbers, Nunito for everything you press or scan. The mic is an 88px/72px rounded square
with six states. Audio has one sound toggle and one quiet replay language. Grade with ordered exact
words plus key points at 60/40, show coverage beside the rail, and keep aggregate percentages and
ranks out of the child's copy. Everything else is superseded research.
