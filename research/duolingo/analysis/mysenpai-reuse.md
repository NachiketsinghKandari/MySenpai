# MySenpai reuse map

> Flow references below point at the full Duolingo library on `research/duolingo-asset`.
> This branch carries only the required subset; see `../REQUIRED.md` for the mobile-to-desktop map.

Duolingo's transferable value is interaction structure, not surface. The palette, type, mascot,
and game economy do not survive the move to Marigold & Ink; the sequencing, feedback anatomy, state
language, and copy discipline do. Voice replaces the input model, so every screen that assumed
tap-to-answer needs a listening state and a typed fallback.

Priorities: **now** = next UI pass on the core loop; **later** = after the loop is stable;
**skip** = do not build.

## Mapping

| MySenpai surface | Duolingo reference | What to reuse | What to change for voice | Priority |
|---|---|---|---|---|
| First-run onboarding | `web/001-onboarding`, `web/003-answering-the-welcome-questions` | One question per screen; top progress bar; reaction in place; disabled-to-enabled commit; reason before permission | Tutor speaks the question, caption below; 3-4 large answers, no mascot; mic permission with "I'll listen while you recite" and a Type option; account is "Later" | now |
| Language / course pick | `web/002-picking-a-course` | Card grid with one anchor, name, one fact | Limit to 3 cards: continue current text, choose a text, join a class. Drop learner counts and flags | later |
| Placement / level check | `web/004-finding-your-level`, `web/005`, `web/006` | Two doors; provisional-result framing ("we'll adjust later"); per-item too easy / too hard; correction sheet | Three read-aloud lines and one recall, not twenty multiple-choice; self-report after each line; typed fallback; no score number | now |
| Home / streak (flame) | `web/007`, `web/010`, `web/027`, `web/028` | Flame-count-week row order; month calendar; 7/14/30/50 milestone rail; goal picker rows | Keep the flame; no loss framing, no "reset to 0"; a missed day is an unlit flame, count stays true; one action: begin today's recitation | now |
| Lesson / recitation session | `web/015`, `web/016`, `web/019` | Fixed shell (exit, progress, one primary); pre-flight card; read/say split; surface stays still | Progress is "Line 2 of 6"; no hearts; Skip becomes "Hear it again"; explicit listening, grading, paused states; one line at a time, full passage optional | now |
| Grading feedback | `web/005/06`, `web/015/04`, `web/016/07`, `web/020/04` | Bottom band keeps the question visible; restate the expected line; one-word verdict; report taxonomy | Four verdicts: clean, close, not yet, nothing heard. Partial credit is first-class; never auto-advance on silence; correction names one word, not the whole line | now |
| Session completion | `web/016/11`, `web/018/01`, `web/019/04`, `web/025/09` | Two stat chips; review before continue; one ceremony | Chips become "lines clean" and "to revisit"; one vermilion stamp, no XP, no confetti; collapse the post-lesson stack (completion, streak, league, promo) to one screen | now |
| Daily goal | `web/001/10`, `web/007/07` | Four-row picker with a plain label on the right | Minutes become lines or minutes; state the number plainly; no "2x more likely" claim | later |
| Progress / guidebook | `web/012`, `web/013`, `web/014`, `web/021/17` | Chapter header plus one secondary; phrase row (audio, target, meaning); tip panels; accordion sections; chart-as-progress | "Chapter 2, Verse 4" plus "Text"; review grouped by lines, words, chapters; no right rail | later |
| Profile | `web/033`, `web/034`, `web/035` | Dashed empty avatar; 2x2 stat tiles; achievement rows with a countable rule | Tiles: days practised, lines recited, chapters, stamps. No followers, cover photo, or social feed | later |
| Settings incl. night mode | `web/038`-`web/041` | Task-grouped rows; comfort toggles first; system-default control; persisted index | Toggles: Spoken prompts, Chimes, Motion, Encouragement, Listening exercises. Night mode is dimmed paper, not black | now |
| Errors / empty states | `web/054/02`, `web/031/02`, `web/009/08`, `web/001/03` | Ghost structure when locked; one-line reason plus one action; inline field error; loading with a reason | Ghost a chapter's line list when empty; "No practice yesterday" as fact, not warning; mic-denied state needs its own copy and recovery | now |
| Microphone / listening states | none in the library | Nothing | Build from scratch: idle, listening with level, processing, nothing heard, too quiet, unclear, cut off, mic denied, browser unsupported. Each has one line of copy and one recovery action | now |

## Decisions

1. **Adopt the fixed session shell, drop the economy.** Exit, progress, one primary, one bottom
   feedback band. No hearts, XP, gems, leagues, chests, or streak freeze anywhere.
2. **Grade after the utterance, but keep the commit explicit in placement.** A lesson can grade
   automatically because the learner pressed "Say it". Placement must wait for "Done" so a
   cough is not a data point.
3. **Four verdicts, not two.** Duolingo is right or wrong. Voice grading needs clean, close
   (meaning right, sound off), not yet, and nothing heard. "Nothing heard" is neutral grey, not
   vermilion; it is a technical fact, not a mistake.
4. **Never auto-advance after silence.** Show "I didn't hear anything" with Retry, Hear it again,
   and Type. This is the largest gap in the reference library.
5. **One primary per view.** Duolingo's post-lesson stack (complete, streak, league, Super) is a
   counter-example. MySenpai: one completion screen, one primary, review as the quiet option.
6. **The correction sheet is the core component.** Expected line, what was heard, meaning, one
   word to fix, Try again. Keep the line visible behind it.
7. **Review before continue.** Put "Review the lines you missed" on the left, "Continue" on the
   right, as `016/11` does. It makes the loop repair-then-move.
8. **Flame, not a scoreboard; fact, not threat.** Weekly row and month calendar; no "you lost it", no
   "watch out", no reset button. The count never goes backwards.
9. **The session is the ceremony.** One stamp at completion, one tutor line, two numbers. No
   confetti, no mascot dance, no full-bleed celebration.
10. **Night mode keeps the paper.** Dim the ground, keep warm ink and the same accent roles. Do
    not create a second brand the way `040/03` creates a black-blue product.
11. **Comfort settings are part of the core, not settings trivia.** Spoken prompts, chimes,
    motion, and encouragement toggles should exist before any account features.
12. **Report taxonomy: four reasons.** "It cut me off", "It heard the wrong word", "The prompt
    audio is wrong", "The expected answer is wrong". No free text in the session; free text in
    the report page if needed.

## Components to build from these patterns

- `TutorLine`: spoken line plus caption, with a small replay control. Replaces the mascot bubble.
- `AnswerRow`: 56px row, selected state as gold hairline plus pale gold, not blue.
- `StatChip`: tinted header strip plus value; used twice per completion.
- `FeedbackBand`: bottom sheet, verdict, expected line, meaning, one-word fix, Try again.
- `SessionHeader`: exit, "Line 2 of 6", one pause control. No hearts.
- `NodeRow`: chapter/verse state with one meaning per state (done, current, locked, review).
- `EmptyState`: ghost structure, one-line reason, one action.
- `ToggleRow`: label, one-line consequence, switch; grouped by task.

## Do not port

- Owl and cast as the voice of the product; speech-bubble personality.
- XP, gems, hearts, energy, leagues, quests-as-currency, streak freeze, monthly badges.
- Super upsells, free-trial interstitials, "more likely to finish" claims, trial countdowns.
- Full-bleed cartoon scenes, 3D clay icons, gradient promo cards, purple challenge modals.
- Loss framing and "Watch out!" copy.
- Three-column desktop chrome on a learning surface.
- Color as an unexplained mode signal (the gold progress bar in `006/04`).
- Estimated outcomes ("15 words in your first week") and any number the product cannot verify.

## What MySenpai must add that the library never shows

- Listening and processing states with a visible level or pulse, and a way to stop.
- Interruption handling: barge-in, pause, resume, and "go back one line".
- Voice commands surfaced as visible buttons: again, slower, stop, skip word.
- Partial credit and a correction ladder: model line, your turn, one-word fix, retry, accept.
- Memory mode: recite without text, with a reveal that does not shame the learner.
- Mic permission rationale, denied recovery, unsupported-browser fallback, and a typed path.
- A recording indicator in vermilion that is always visible while the mic is live.
- Latency design: a placeholder for the next line while grading, and no spinner that outlasts
  the learner's patience.
- Per-line audio in the session report, for the learner and for the teacher.

## Mobile decisions for MySenpai

The phone captures change or confirm the following. Everything else in the map stands.

1. **Session shell: adopt the phone lesson shell.** X top-left, a labeled progress track ("Line 2
   of 6"), one status item (the flame), the exercise in the top-middle, and the commit or mic in the
   bottom third. Drop the help icon, the energy pill, and the combo counter.
2. **Commit and mic are bottom-anchored and full width.** The phone proves a 50px pill inside the
   safe area is reachable and stable. Use it for "Check" and "Begin line"; secondary actions are
   text buttons above or below it.
3. **Feedback is a bottom sheet sized to the verdict.** Correct: two lines and Continue, about
   20-25% of the screen. Close: add the one-word fix. Not yet or nothing heard: add the expected
   line, meaning, and retry, up to 40%. Keep the line visible above the sheet.
4. **Adopt the pass-with-correction state.** A jade sheet that says "One sound to fix" and marks
   the syllable in gold is the mobile answer to partial credit; vermilion is reserved for "not yet".
5. **Push-to-talk is the default turn model; composer plus transcript is the fallback.** The video
   call's tap-to-speak / tap-to-send, with the button disabled while the tutor speaks, is the
   clearest model. The roleplay's transcribe-edit-send is right for free response. For the report,
   use the per-turn verdict strip plus one key takeaway (`017/11`, `018/17`).
6. **Listening must be visible and stoppable.** The library only turns a button into a waveform.
   MySenpai adds a "Listening" label, a level or pulse, elapsed seconds, and Stop. This confirms the
   gap with evidence.
7. **A timed quiet mode replaces a permanent disable.** "We'll skip speaking for 15 minutes" in
   amber is the model; restate as "Quiet mode for 10 minutes" with a visible end time and a Type
   fallback.
8. **Fixed-length sessions use a labeled milestone track.** Adopt the rapid-review 5/10/20 track as
   "1/6 ... 6/6"; keep the thin bar for open-ended practice.
9. **Streak: object header, count, week row, month with run pills.** The flame is the streak mark and
   the header stays paper, not orange. Two stat pills: days practised, days rested. No freezes, no
   friend streaks, no countdowns.
10. **Continuation surfaces: one factual resume card.** Copy the Live Activity and Dynamic Island
    content (session name, lines remaining, elapsed time, streak) without the loss countdown. It is
    the best mobile idea for a device picked up in short sessions.
11. **Navigation: three tabs maximum, icon plus label.** The six-tab icon-only bar confirms that
    labels cannot be assumed. Use Home, Practice, Progress; settings lives behind the profile gear.
12. **Do not build the reward carousel or the eleven-screen post-lesson run.** One completion
    screen, two numbers, review as the secondary action.
