# Stitch design review ledger

Status: **review open**, 12 December 2026. Branch: `feat/student-marigold-ink` (the app preview; the design review is the gate).

This is the single place to record what you want changed in the Stitch reference. It does not replace the decision register; it is the queue that feeds it.

## Authority and baseline

- Decision authority: `docs/design/DECISIONS.md`. The register wins when a screen disagrees.

- Cross-surface spec: `docs/design/stitch/stitch-global.md`.

- Per-screen spec: `docs/design/stitch/student-screens.md` and `teacher-screens.md`.

- Visual baseline: the 95 frames in the Stitch project `7293747258423088128` — 47 mobile and 48 desktop frames. One design-system card.

- Review is not a license to reopen a locked decision. If a comment changes one, it must say which decision it supersedes and why.


## How a comment moves

1. **Log it** — reply in chat with the batch/frame number and a severity, or write it in the Comment column below. Stitch comments are also fine; I will transcribe them here.

2. **Triage it** — every comment becomes one of: `Decision` (change `DECISIONS.md` first), `Spec` (change the Stitch pack), `Screen` (patch the live frame), or `App` (only after sign-off).

3. **Apply in order** — decision → spec → Stitch → re-audit → screenshot. Never patch a screen around a decision that has not moved.

4. **Close it** — re-review the frame, then set the row to `Done` or `Approved`.


## Severity

- **Blocker** — violates a locked decision, breaks the flow, or makes the screen unreadable at 390/320.

- **Change** — a visual, content, or interaction change inside the decisions.

- **Question** — needs a product decision; no patch until answered.

- **Polish** — non-blocking; fits after the must-fix set.


## Status

- `Pending` — not reviewed yet.

- `Change` — a comment is logged and a patch is queued.

- `Blocked` — needs a decision from you.

- `Done` — patched and re-audited.

- `Approved` — reviewed, no change.


## The nine batches

### Batch 1 — Arrive and home — 14 frames

Focus gates: Token, action, paper, copy, state, mascot, accessibility, inventory.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 1.1 | Student sign in | `student-sign-in.html` | `student-sign-in-desktop.html` | Pending | |
| 1.2 | Create account | `create-account.html` | `create-account-desktop.html` | Pending | |
| 1.3 | Join your class | `join-your-class.html` | `join-your-class-desktop.html` | Pending | |
| 1.4 | Join your class — expired invite | `join-your-class-expired-invite.html` | `join-your-class-expired-invite-desktop.html` | Pending | |
| 1.5 | Student home | `student-home.html` | `student-home-desktop.html` | Pending | |
| 1.6 | Student home — no assignment | `student-home-no-assignment.html` | `student-home-no-assignment-desktop.html` | Pending | |
| 1.7 | Student home — loading | `student-home-loading.html` | `student-home-loading-desktop.html` | Pending | |

### Batch 2 — Recite core — 14 frames

Focus gates: Token, action, mic, audio, paper, copy, state, mascot, accessibility.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 2.1 | First-run mic primer | `first-run-mic-primer.html` | `first-run-mic-primer-desktop.html` | Pending | |
| 2.2 | Question 3 of 6 — listening | `question-3-of-6-listening.html` | `question-3-of-6-listening-desktop.html` | Pending | |
| 2.3 | Question 3 of 6 — partial feedback | `question-3-of-6-partial-feedback.html` | `question-3-of-6-partial-feedback-desktop.html` | Approved | Rebuilt to L3: sentence strip, status + coverage lines; inline exchange removed |
| 2.4 | Question 3 of 6 — model answer | `question-3-of-6-model-answer.html` | `question-3-of-6-model-answer-desktop.html` | Pending | |
| 2.5 | Question 3 of 6 — type instead | `question-3-of-6-type-instead.html` | `question-3-of-6-type-instead-desktop.html` | Pending | |
| 2.6 | Question 3 of 6 — mic blocked | `question-3-of-6-mic-blocked.html` | `question-3-of-6-mic-blocked-desktop.html` | Pending | |
| 2.7 | Ask Senpai — bottom sheet / dialog | `ask-senpai-bottom-sheet.html` | `ask-senpai-dialog-desktop.html` | Pending | |

### Batch 3 — Complete, report, learn, progress, upload — 12 frames

Focus gates: Token, action, audio, paper, copy, state, accessibility.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 3.1 | Chapter complete | `chapter-complete.html` | `chapter-complete-desktop.html` | Pending | |
| 3.2 | Your recitation — session report | `your-recitation-session-report.html` | `your-recitation-session-report-desktop.html` | Pending | |
| 3.3 | The answers — Nutrition in Plants | `the-answers-nutrition-in-plants.html` | `the-answers-nutrition-in-plants-desktop.html` | Pending | |
| 3.4 | My progress | `my-progress.html` | `my-progress-desktop.html` | Pending | |
| 3.5 | Offline — last chapter readable | `offline-last-chapter-readable.html` | `offline-last-chapter-readable-desktop.html` | Pending | |
| 3.6 | Upload question answers | `upload-question-answers.html` | `upload-question-answers-desktop.html` | Pending | |

### Batch 4 — Teacher studio, class, student, session — 14 frames

Focus gates: Token, action, audio, paper, copy, state, accessibility.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 4.1 | Teacher studio — zero classes | `teacher-studio-zero-classes.html` | `teacher-studio-zero-classes-desktop.html` | Pending | |
| 4.2 | Teacher studio | `teacher-studio.html` | `teacher-studio-desktop.html` | Pending | |
| 4.3 | Create class — new class | `create-class-new-class.html` | `create-class-new-class-desktop.html` | Pending | |
| 4.4 | Class detail — Class 7B | `class-detail-class-7b.html` | `class-detail-class-7b-desktop.html` | Pending | |
| 4.5 | Student detail — Meera | `student-detail-meera.html` | `student-detail-meera-desktop.html` | Pending | |
| 4.6 | Session detail — Nutrition in Plants | `session-detail-nutrition-in-plants.html` | `session-detail-nutrition-in-plants-desktop.html` | Pending | |
| 4.7 | Class board | `class-board.html` | `class-board-desktop.html` | Pending | |

### Batch 5 — Teacher authoring, doubts, account — 16 frames

Focus gates: Token, action, mic/audio, paper, copy, state, accessibility.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 5.1 | Add a chapter — upload PDF | `add-a-chapter-upload-pdf.html` | `add-a-chapter-upload-pdf-desktop.html` | Pending | |
| 5.2 | Review extraction — check what we read | `review-extraction-check-what-we-read.html` | `review-extraction-check-what-we-read-desktop.html` | Pending | |
| 5.3 | Chapter editor — Nutrition in Plants | `chapter-editor-nutrition-in-plants.html` | `chapter-editor-nutrition-in-plants-desktop.html` | Pending | |
| 5.4 | Assign to class — publish gate | `assign-to-class-publish-gate.html` | `assign-to-class-publish-gate-desktop.html` | Pending | |
| 5.5 | Doubts board — Class 7B | `doubts-board-class-7b.html` | `doubts-board-class-7b-desktop.html` | Approved | Brand bar + account control present (D21) |
| 5.6 | My doubts | `my-doubts.html` | `my-doubts-desktop.html` | Pending | |
| 5.7 | Doubt detail — answered by Senpai | `doubt-detail-answered-by-senpai.html` | `doubt-detail-answered-by-senpai-desktop.html` | Pending | |
| 5.8 | Your account — settings | `your-account-settings.html` | `your-account-settings-desktop.html` | Pending | |

### Batch 6 — System and edge — 5 frames

Focus gates: Token, action, paper, state, accessibility, inventory.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 6.1 | Page not found | `page-not-found.html` | `page-not-found-desktop.html` | Pending | |
| 6.2 | Generic error | `generic-error.html` | `generic-error-desktop.html` | Pending | |
| 6.3 | Admin — shared content (later) | `admin-shared-content-later.html` | `—` | Pending | |

### Batch 7 — Positive feedback states — 6 frames

Focus gates: D13 cue timing, held completion, one gold, no confetti.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 7.1 | Question 3 of 6 — All Correct (L4a) | `question-3-of-6-all-correct.html` | `question-3-of-6-all-correct-desktop.html` | Approved | Correct chime as Senpai reads the answer back with jade underlines |
| 7.2 | Question 3 of 6 — Read-back Landed (L4b) | `question-3-of-6-readback-landed.html` | `question-3-of-6-readback-landed-desktop.html` | Approved | Read-back lands, then the correct chime |
| 7.3 | Chapter Complete — All Six (L7a) | `chapter-complete-6-of-6.html` | `chapter-complete-6-of-6-desktop.html` | Approved | Held completion card; completion cue is the fanfare |

### Batch 8 — Spaced review — 6 frames

Focus gates: D23 scope choice, one gold, held completion, streak and words counting, no XP.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 8.1 | Spaced review — Due for review (SR1) | `spaced-review.html` | `spaced-review-desktop.html` | Approved | Mix / by subject / by chapter scopes, 5/10-minute length, one gold start |
| 8.2 | Spaced review — Question 2 of 5 (SR2) | `spaced-review-session.html` | `spaced-review-session-desktop.html` | Approved | L2 shell, review labels, square brick mic, no gold |
| 8.3 | Spaced review — Complete (SR3) | `spaced-review-complete.html` | `spaced-review-complete-desktop.html` | Approved | Held card; counts toward the streak day and words said |

### Batch 9 — Upload reading and check-answers — 8 frames (6 new, 2 rebuilt)

Focus gates: D14 loading/error states, skeleton without spinner, D7 inline mic per question, one gold on review screens, zero gold while reading.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 9.1 | Upload — Reading the Page (U2) | `upload-reading.html` | `upload-reading-desktop.html` | Approved | Steps card, skeletons, `Reading the page…` pill, quiet Cancel |
| 9.2 | Upload — Check Your Answers (U3) | `upload-check-answers.html` | `upload-check-answers-desktop.html` | Approved | Mic + Edit per question; say the answer or type it |
| 9.3 | Review Extraction — Reading the Pages (S6 state) | `chapter-reading.html` | `chapter-reading-desktop.html` | Approved | Thumbnail strip + six skeletons; nothing saved yet |
| 9.4 | Review Extraction — Check What We Read (S6 rebuilt) | `review-extraction-check-what-we-read.html` | `review-extraction-check-what-we-read-desktop.html` | Approved | Rebuilt: per-question mics replace the disabled voice row |

### Batch 10 — App ahead of design, caught up — 2 frames

Focus gates: D7 inline voice (44px mic), one visible gold (donor sticky primary hidden while the sheet is open), proposal diff honesty, override gating before apply.

| # | Frame | Mobile | Desktop | Status | Comment |
|---|---|---|---|---|---|
| 10.1 | Edit by instruction (S7 state) | `edit-by-instruction.html` | `edit-by-instruction-desktop.html` | Approved | Sheet over editor; Current vs Suggested; trap line; Apply disabled until override |

Spec-only, no standalone frame by design: X-10 Install app (state inside A1/X-05) and X-11
text-only session (state of L2/L5) — spec'd in `stitch-global.md` 13 Dec 2026.

## Sign-off gate

The design is signed off only when all of these are true:

- All 95 frames are `Approved` or `Done`.

- Zero open `Blocker` and zero open `Question` rows.

- `DECISIONS.md`, the global spec, and the screen packs agree with the frames.

- The Stitch design-system card matches D2–D8 (currently the one open operational item).

- The 95-frame audit passes: 0 hard bans, at most 2 un-authored soft tells per screen.

- Then, and only then, the app overhaul starts from the parked preview branch.


## What is already closed

- The 88/72px square mic and six states are live across the recitation frames.

- Audio controls are live: sound toggle, inline replay, primary player exception.

- The paper ruling is one shared 28px rule on all 95 frames. It was `.02` ink, which reads as no ruling at all on real displays; it is now `.055` and verified visible on paper.

- Top-level screens carry a 56px sticky brand bar (surface fill, hairline under, the sprout app mark at left) instead of a “MySenpai” text wordmark; focus screens keep their logo-free app bar.

- `my-progress` percentile and `class-board` top-three podium are removed.

- The streak reads **days**, not weeks, across the register, specs, and six live frames.

- Positive-feedback states are specified: all-correct (L4a), read-back landed (L4b), and the all-six completion variant (L7a). Frames are authored in `docs/design/stitch/frames/` and on the canvas (95 frames); the twenty-six local copies (eight feedback including the rebuilt partial-feedback pair, six spaced-review, six upload-flow, two rebuilt review-extraction, two doubts-board, two edit-by-instruction) are byte-identical to their canvas uploads.

- The correct and completion cues are specified and implemented as a synthesised module (`app/src/lib/feedbackAudio.ts`): C5–G5 450ms, C5–E5–G5 720ms, gesture-gated, muteable, no samples.

- Lamp & Leaf, the diya, the Daily Leaf, Tara, and the Kokeshi mic are retired.

- Upload processing is framed on both sides (U2 student reading, S6 teacher reading), and both review screens (U3 student, S6 teacher) carry a 44px mic per question: fix a line by saying it, or tap Edit to type it. The S6 rebuild retires the disabled pilot voice row.


## Start here

Recommended first pass: **Batch 2, the recite core**. It is the riskiest surface and the one the product is judged on. Batch 1 is the warm-up if you prefer to start at the entry point.


## Color and colorblindness audit — 12 December 2026

The palette is mostly safe because status is carried by words, numbers, shapes, and light/dark polarity — not hue alone. Three contrast failures and one spec conflict are real.

| Pair | Ratio | Verdict |
|---|---:|---|
| Ink `#1C1B18` on paper | 15.03:1 | AA |
| Ink-soft `#3E3A33` on paper | 9.87:1 | AA |
| Muted `#5E5A50` on paper | 6.00:1 | AA |
| Jade `#2F6B4F` on paper | 5.49:1 | AA |
| Brick `#B3402E` on paper | 4.97:1 | AA |
| Action-text `#7A4E00` on paper | 6.28:1 | AA |
| Ink on gold `#F2B134` | 9.11:1 | AA |
| Paper on jade | 6.19:1 | AA |
| Paper on brick | 5.60:1 | AA |
| **Partial `#C98A00` as text on paper** | **2.57:1** | **FAIL — normal and large text** |
| **Paper on partial fill** | **2.90:1** | **FAIL — small number** |
| **Gold underline on paper** | **1.65:1** | **FAIL — non-text 3:1** |

- **Fix 1 — partial text.** Use `action-text #7A4E00` (6.28:1) for the words `One more pass`; keep mustard only as a fill. Applied in the app preview; the Stitch frames and screen pack need the same change.
- **Fix 2 — partial node number.** Use `ink #1C1B18` on the mustard fill (5.84:1), not paper. Applied in the app preview; the spec already says ink, so any live frame with a paper number is the outlier.
- **Fix 3 — link underline.** A gold underline at 1.65:1 fails non-text contrast and conflicts with D3 (“marigold is a fill, never text, border, icon, tint, or glow”). Use `action-text` (6.28:1) or ink (15.03:1). Applied in the app preview and the legacy `.text-link`; the Stitch pack’s “marigold underline” line needs to change to match D3.
- **Watch — jade vs brick.** They are close in luminance (~5.0 vs 5.6 against paper). The report rows keep the words `Complete` / `One more pass`, so they are not colour-only. Do not remove the status word or rely on the rail colour alone.
- **Safe.** The mic uses shape and label changes; the week strip uses dark/light fills, dashed weekends, and an underline for today; the gold button keeps a 9.11:1 ink label and a dark 3px ledge, so it survives grayscale and red-green simulation.
- **Legacy drift.** `.studio-turn.is-assistant` still has a gold left border and a gold tint in `styles.css`; the app overhaul replaces those with the D3 roles. The legacy `.text-link` underline is fixed to `--amber-deep` for now.
