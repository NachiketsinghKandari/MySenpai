# Plan — fixes from the 13 Dec end-to-end pass

Status: implementation plan. Branch: `fix/e2e-quirks`, based on `origin/main`
(`97da4a4`). The E2E pass ran on the merged PR #15 build; `origin/main` has since
moved to PR #17, but the tutor turn loop is unchanged except for a grading helper.

## Evidence

- English voice: the spoken answer ended “and release oxygen.” but grading used
  “…and release.” The late final with “oxygen” was logged as
  `Ignored late final during playout`. Deepgram’s batch API on the same WAV heard
  “oxygen” with 1.0 confidence.
- Marathi voice: the final transcript was cut mid-word (`…नाव भू`) and graded
  `0/4`; the complete late final (`…भूलू होते.`) was ignored. Batch Deepgram heard
  the full sentence.
- Typed fallback: with the typed panel open for 57 s, the idle coach spent all
  three assists, entered reveal/read-back, and then treated the correct typed
  answer as a read-back. The question closed incomplete (`0/4`), and the report
  said 5 of 6 questions answered.
- Mobile 390/320: `.stats-strip` is hidden, which also removes “Join another
  class”; the account popover has no join route.
- Teacher chapter language switch: prompts changed to Hindi but the answer and
  key points stayed English, with no warning.
- Smaller: destructive class-code rotation has no confirmation; teacher
  transcript repeats the assistant question and shows `Read-back cap reached.`;
  empty session says the transcript is complete and also that there is none;
  offline shows “Failed to fetch”; Learn has two `<main>` landmarks; session
  creation accepts an unknown language.

## Goals

1. Never grade a truncated provider final when the tail is still in flight.
2. Never coach a child who is typing or still waiting for microphone access.
3. Stop the teacher language switch from creating a half-translated chapter.
4. Fix the small, unambiguous UX/API defects found in the same pass.

## Non-goals

- Renaming Tara, removing the avatar/XP, or migrating the palette (register O5 /
  known gaps).
- Auto-translating answers or key points.
- Counting abandoned sessions differently.
- Building a point-focused practice session from the report CTA; this plan keeps
  the CTA honest instead of adding a new session-focus feature.
- Changing the locked “points said exactly” copy (D10).

## Phase 1 — voice turn correctness (P0)

### 1. Provider final settle

The VAD stop already arms one deadline at `speech_end + turn_silence_s`; the
deadline path also waits `stt_final_grace_s` (0.5 s). A provider final arriving
while the VAD is quiet currently calls `_commit_pending_stt()` immediately,
bypassing that grace. That is the truncated-final bug.

Change `TutorProcessor` so a provider final is accumulated and the existing
deadline owns the decision:

- Append the final segment and clear the superseded interim.
- Send the `transcript.partial`/heard update.
- If the VAD is quiet, call `_arm_confirmation_after_final()` instead of
  `_commit_pending_stt()`.
- Keep `_commit_pending_stt()` for the explicit flush/shutdown paths.

Regression test: a truncated final followed by the tail final must leave both
segments in `_pending_stt` and must not call `_commit_pending_stt` from the
final handler. A real voice smoke re-run should show the Marathi/English tail in
the graded progress.

Risk: one additional settle window (~0.5 s) before grading. Acceptable for
correctness; the existing grace was designed for this.

### 2. Student input state (typed / mic opening)

Add a client control message:

```json
{"type": "input", "state": "opening" | "ready" | "typing"}
```

- New `TutorInputStateFrame`; parse in `wire_serializer.py`; default state
  `ready` so old clients keep the current behaviour.
- `TutorProcessor` cancels the idle timer on `opening`/`typing`, refuses to arm
  it in those states, and re-arms it on `ready`.
- `handle_student_text` returns the state to `ready` once a typed answer is
  submitted.
- RecitePage sends `opening` before requesting the microphone, `ready` when the
  capture stream is active, and mirrors `typedOpen` (`typing` when open,
  `ready` when closed); on socket open it resumes the current state.
- The “Opening the mic…” status is no longer able to trigger a reveal while the
  permission prompt is unresolved.

Tests: serializer round-trip; idle timer is not armed for opening/typing and is
armed again for ready; typed submission resets the state.

## Phase 2 — content and UX defences (P1)

### 3. Language-switch guard

`check_language_switch` checks prompts only. Also require the target chapter’s
answer to be in the target script (and the key points where practical), with a
clear teacher-facing message. This stops the Hindi-prompts/English-answers
hybrid. Tests cover English→Hindi with an English answer (refused), Hindi→English
with a Hindi answer (refused), and a matching chapter (allowed).

### 4. Mobile join entry

Add “Join a class” to the student account popover, linking to `/join`, and close
the popover on navigation. Use an existing Lucide icon and the existing popover
link style; no new hue or primary action. This restores the mobile route that the
hidden stats strip removed.

### 5. Destructive invite actions

Use the existing two-step confirmation pattern (like roster Remove/Keep) for
“New code”, “New link”, and “Revoke link”. No new modal primitive. The first
click reveals the confirm action; cancel keeps the current value.

### 6. Teacher transcript and empty states

- Show the question context only for student lines, or only when it differs from
  the spoken text, so assistant lines are not duplicated.
- Hide internal system lines (`Read-back cap reached.`) from the teacher
  transcript; keep them in the stored transcript.
- Use a neutral session-summary title for teachers instead of the student
  headline (“You built a strong start.”).
- Empty session copy: “No transcript was saved for this session.” only.

### 7. Small defects

- Map network/`Failed to fetch` errors to “Check your connection and try again.”
- Change the inner `.learn-main` landmark from `<main>` to `<div>`; keep the one
  global main.
- Reject unknown session languages with 400 instead of silently falling back.
- Student streak of 0 reads “No streak yet”; the account popover uses the same.
- Report next-step sentence: only show “One answer, said out loud, is enough for
  today.” when fewer than two questions were completed; otherwise omit it.
- Report CTA label: “Start chapter practice” (honest; it starts at question 1).
- Signup app-language hint: say it changes the chapter words, not all buttons.

## Test plan

Backend:

- `cd api && .venv/bin/python -m pytest -q`
- Ruff E9/F on changed files.
- New tests: final settle, input state, language guard, session language 400.

Frontend:

- `cd app && npm test`
- `cd app && npm run build`
- Screenshots at 390 and 1440 for the account popover/join, the report card, and
  the teacher invite confirmation.
- Audit: `node .opencode/skills/interface-craft/scripts/audit-ui.mjs --page=<path>`
  for changed pages (or `--all`).

Repository:

- `python3 scripts/check_code_clarity.py`
- CI green on the branch.

## Commit order

1. `fix(voice): let the turn deadline absorb a provider-final tail`
2. `fix(voice): pause coaching while the child is typing or mic is opening`
3. `fix(content): require target-language answers before a chapter language switch`
4. `fix(web): restore the mobile join route and guard invite rotation`
5. `fix(teacher): clean up transcript and empty-session copy`
6. `fix(api): reject unknown session languages`
7. `fix(web): map network errors, fix Learn landmarks, and tighten small copy`
