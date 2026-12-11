# Feedback motion: the correct answer and the held completion

Status: design prototype, 10 December 2026.
Scope: two positive-feedback moments for MySenpai, with motion and synthesized sound.
Files:

- `app/public/design/feedback-motion.html` — the prototype
- `docs/design/research/feedback-motion.md` — this note

The prototype uses the Marigold & Ink foundation tokens (`#F6EFDF` paper, `#1C1B18` ink,
`#2F6B4F` jade, `#F2B134` marigold) because the held Chapter Complete card is specified on that
foundation. The palette roles are unchanged: marigold is the one action, jade is progress, and no
error colour appears in either positive moment. The two Google fonts are Crimson Pro and Nunito,
the pair already used by the design pages.

## 1. What is on the page

1. **Correct answer, 390 × 844.** The exercise stays visible above a bottom sheet that occupies
   about 30% of the screen. The sheet rises, the tick draws, and the verdict and corrected sentence
   hold still. One marigold `Continue`; one quiet `Hear it again`.
2. **Chapter complete, 390 × 844.** The existing held completion card: chapter, `6 of 6`, the six
   numbered rail circles, the week strip, and one marigold `See my summary`. The deferred
   celebration is six jade fills and one settle on the streak count.
3. **Correct answer, 1440 × 900.** The same sheet and exercise, held to a 760px column at the bottom
   of a 1440 frame.

Each specimen has a board-level `Replay the moment` trigger and a visible 44px sound toggle. The
page loads in the final state. Nothing animates or makes a sound on load.

## 2. Timings

### Correct answer

| Beat | Timing | Easing / method | Notes |
|---|---|---|---|
| Sheet rise | 220ms | `cubic-bezier(.22, 1, .36, 1)` | `translateY(12px)` → `translateY(0)` |
| Tick draw | 260ms | `cubic-bezier(.22, 1, .36, 1)` | `pathLength="1"`; `stroke-dashoffset` 1 → 0 |
| Verdict and sentence | present with the sheet | — | No separate fade or stagger |
| Chime | 450ms | Web Audio schedule | C5 at 0ms, G5 at 150ms; each note 300ms |
| Exit | none | — | In production, `Continue` advances to the next question |

The 20px tick is jade, stroke 2.2, round caps and joins. It is the only drawn mark in the sheet.
The verdict is 21px Crimson Pro; the corrected sentence is 15px Crimson Pro in `--ink`.

### Chapter complete

| Beat | Timing | Notes |
|---|---|---|
| First rail fill | 140ms after trigger | Deferred so the card is read before it moves |
| Six rail fills | 60ms apart | 140, 200, 260, 320, 380, 440ms |
| Each fill transition | 160ms | Background, border, and number colour |
| Last fill ends | 600ms | — |
| Streak count settle | 650ms, 260ms | `scale(1)` → `scale(1.12)` at 42% → `scale(1)` |
| Still | 910ms onward | No loop, no idle motion |
| Completion chime | starts 120ms after trigger | C5–E5–G5; 720ms of notes |

The six rail circles are all jade in the final state. The number that scales is the `3` in
`3 weeks in a row`, inside the week card. It is a single swell and return, not a bounce: the
keyframes never undershoot 1, and the easing is `ease-in-out`.

## 3. Correct-answer sheet anatomy

At 390 × 844 the sheet is 253px tall (30% of 844); its top edge sits at y = 591. The exercise card
is centred in the remaining stage above it, so the question, the child's words, and the landed
points stay visible while the sheet is open.

Top to bottom:

1. **Verdict row.** 20px jade tick + `That landed.` (21px serif). No stamp, no badge.
2. **Corrected sentence.** `Plants make food from sunlight, water and carbon dioxide.` at 15px
   `--ink`. The exercise above shows what the child actually said; the sheet shows the tidied
   sentence. This is the specific correction, not generic praise.
3. **Actions.** Marigold `Continue` (48px high, 13px radius, 3px `--gold-deep` ledge) and a quiet
   underlined `Hear it again` (44px target).

There is no full-screen takeover, no confetti, and no mascot. The sheet is a layer inside the
screen, not a modal over the exercise.

## 4. Completion sequence

The completion is the held card, not an overlay. It is one screen with no app bar; the sound toggle
floats at the top right. The sequence is deliberately smaller than the arrival of the card:

1. The card is fully readable on the first frame. `Chapter complete`, the headline, `6 of 6 answered`,
   and the six circles are present.
2. On the trigger, the six numbered circles fill to jade left to right, 60ms apart.
3. The `3` in `3 weeks in a row` scales once and settles.
4. The card is still. There is no confetti, no fireworks, no camera shutter, and no second screen.

`See my summary` is the only marigold object. `Back to home` is a quiet text link. The week strip
uses jade for practised days, a solid hairline for the missed day, and a dashed hairline for rest
days; no red, no grey "lost" state.

## 5. Sound design

### 5.1 Graph

Every note uses the same graph. The filter and master gain are created once, on the first user
gesture; each note creates its own oscillator and envelope.

```text
OscillatorNode (triangle, f)
  → GainNode (per-note envelope)
  → BiquadFilterNode (lowpass, 2600 Hz, Q 0.5)
  → GainNode (master, 0.12)
  → AudioContext.destination
```

There is no reverb, compressor, sample, or network request. The triangle wave gives a little body
without the edge of a saw; the lowpass removes the upper partials that would make a quiet cue
sound sharp.

### 5.2 Frequencies

Equal temperament, A4 = 440Hz:

| Note | Frequency |
|---|---|
| C5 | 523.251Hz |
| E5 | 659.255Hz |
| G5 | 783.991Hz |

**Correct answer (two notes, 450ms total):**

| Voice | Start | Duration | Ends |
|---|---|---|---|
| C5 | 0.00s | 0.30s | 0.30s |
| G5 | 0.15s | 0.30s | 0.45s |

**Completion (three notes, 720ms total, scheduled 120ms after the gesture):**

| Voice | Start | Duration | Ends |
|---|---|---|---|
| C5 | 0.00s | 0.34s | 0.34s |
| E5 | 0.14s | 0.36s | 0.50s |
| G5 | 0.28s | 0.44s | 0.72s |

The completion is a major arpeggio that ends on the fifth, so it resolves without a bright octave.
It is 270ms longer than the correct-answer cue, which is enough to feel like a finish rather than
another answer.

All cue start times are relative to the scheduled start, which is
`AudioContext.currentTime + 0.02`. The 20ms safety offset keeps the first note out of the past; the
completion's first note therefore sounds about 140ms after the gesture, alongside the first rail
fill.

### 5.3 Gain envelope

For each note, at `start`:

```js
gain.setValueAtTime(0.0001, start);
gain.exponentialRampToValueAtTime(0.28, start + 0.035);
gain.exponentialRampToValueAtTime(0.0001, start + duration);
oscillator.stop(start + duration + 0.03);
```

- The 35ms exponential attack is the "gentle" part; it is not a linear fade from zero, which would
  click or sound limp.
- The decay is exponential to `0.0001`, not to zero, so the curve never reaches a discontinuity.
- The oscillator stops 30ms after the envelope's end, so the tail is silent before the node is
  torn down.
- Peak budget: the worst case is three overlapping voices at `0.28` each = `0.84`; the master gain
  is `0.12`, so the graph's peak is `0.84 × 0.12 = 0.1008`. The two-note cue peaks at
  `0.56 × 0.12 = 0.0672`. Both are under the 0.12 ceiling.
- The triangle wave's fundamental is below its peak amplitude, so the measured signal is lower than
  this conservative bound.
- One cue at a time. A cue requested while the previous cue is still sounding returns `false`; the
  visual moment still runs. This keeps the worst case at a single cue's `0.1008`, not the sum of
  overlapping replays.

### 5.4 Start policy and failure

- `AudioContext` is created lazily inside `ensureContext()`, which is called only from a click
  handler: `Replay the moment`, `Continue`, `Hear it again`, or `See my summary`.
- On load, `window.__feedbackDemo.sound().context` is `"none"`. After a real click it is
  `"running"`.
- If `AudioContext` is unavailable, construction throws, `resume()` rejects, or a node call throws,
  the cue returns `false` and the visual moment still runs. Nothing is logged to the console.
- If the context is not running, `resume()` is called with a `.catch(() => {})`.
- The cue never loops. There is no negative cue anywhere in the file.

### 5.5 Mute

- One `enabled` flag drives both cues. All visible toggles (`[data-sound-toggle]`) are synchronized:
  `aria-pressed="true"` when sound is on, `false` when muted, with the matching speaker / speaker-X
  icon and `title`.
- Default is on. The toggle is 44 × 44px and appears on both 390 specimens and the 1440 view.
- Muting stops notes already in flight: each active envelope ramps to `0.0001` with
  `setTargetAtTime(..., 0.01)`, and the oscillator stops 50ms later. Future cues return before
  creating a context.
- The visual sequence never checks the sound flag. Muting removes sound only; it does not skip the
  tick, the rail fills, or the settle.
- Toggling sound does not create an `AudioContext`; only a cue does.

## 6. Reduced motion, mute, and other states

| State | Correct answer | Chapter complete | Sound |
|---|---|---|---|
| Default, first load | Final state: sheet in place, tick complete | Final state: all six circles jade, no scale | None |
| `prefers-reduced-motion: reduce` | No rise, no tick draw; final state set immediately | All six circles filled immediately; no streak scale | Same cues, still on |
| Muted | Visual runs unchanged | Visual runs unchanged | No cue; active notes stopped |
| Audio blocked | Visual runs unchanged | Visual runs unchanged | No error; `cue()` returns false |
| 320px width | Sheet stays at 30%; sentence and actions wrap; 252px content fits 844 | Card content ends about 707px inside the 844px screen; no horizontal overflow | — |
| Keyboard | Replay, toggle, `Continue`, and `Hear it again` are focusable | Replay, toggle, `See my summary`, `Back to home` are focusable | Toggle reachable |
| Focus | 2px ink ring at 3px offset | Same | Same |
| 200% text | The sheet can grow; the exercise stage scrolls | The completion body scrolls if needed | — |

The initial state matters: the page is complete without motion. A child who has reduced motion on,
or a browser that blocks audio, still sees the verdict and the completion card. The animation is an
enhancement to a state that already exists, not a prerequisite for it.

## 7. Why this shape

Duolingo's useful lesson is **specific correction, contained affect**. Its correct-answer sheet
keeps the exercise visible and puts the sentence in the sheet; its big celebration is saved for the
end. MySenpai already has a better colour split than Duolingo's green/rose moral pair: jade is
landed, marigold is the action, and no red appears in a positive moment.

This prototype keeps the correction in place, keeps the affect low, and saves the larger sequence
for the chapter end. The completion is a held card, not a takeover; the celebration is six small
fills and one settle, not confetti. There is one gold action per screen.

The sound follows the same rule: two notes for an answer, three for a finish, both short and soft.
The cue is information ("that landed", "the chapter is done"), not a reward slot machine.

## 8. Three risks

### 8.1 Cue fatigue and classroom noise

A chime on every correct answer can become a slot-machine loop, especially on a shared phone or in
a classroom where several children are practising. A child with sensory sensitivity may find it
more aversive than the team expects.

Mitigations in this prototype: one cue per recorded answer, a hard peak of 0.1008, a visible 44px
mute that is respected by both cues, no sound on load, no loop, and no negative cue. The next
product decision is whether sound should default off in a class setting or be controlled by the
teacher; the prototype does not decide that.

### 8.2 Completion inflation at partial coverage

The fill sequence can read as "you mastered the chapter" even when the child answered two of six
questions. Celebrating completion at low coverage teaches that finishing is the goal.

Mitigation: the animation must never replace the count. The full six-circle fill and the streak
settle belong to the `6 of 6` variant only. The partial or early-end variant keeps the held card,
states the real count, and uses the quieter ending with no "all six" copy. If coverage is below the
teacher's threshold, the heading can still be `Chapter done.`, but the next line is the truth.

### 8.3 Audio/motion desync, browser policy, and the open mic

Web Audio is scheduled on the audio clock; the visual sequence uses CSS transitions and timers.
Background-tab throttling can pause the timers, leaving the rail half-filled; iOS Safari can suspend
the context; and a cue fired while the microphone is still open would be recorded and played back
to the child.

Mitigations: start the context from the gesture, `resume()` with a catch, keep the visual
independent of the audio result, and provide a final-state fallback under reduced motion. In
production, gate every cue on `micOpen === false` and fire the answer cue only after the recorder
has closed. For the completion sequence, use one timeline (or a final-state timeout) so a throttled
tab cannot strand the card between fills.

## 9. Verification

Checked in headless Chromium 159 (Chrome for Testing) with the page served over
`http://127.0.0.1:8765/feedback-motion.html`, with no autoplay-policy override:

- **Console:** no console errors and no uncaught exceptions.
- **Overflow:** `scrollWidth === clientWidth` at 320, 390, and 1440. At 320 the two phone screens
  are 280px wide with `scrollWidth 280`; the correct sheet is 252px tall with its actions ending at
  814px inside the 844px screen.
- **Tick:** 1px on the first frame, 0.730px at 31ms, 0.146px at 98ms, and 0px from 281ms onward.
  The final computed `stroke-dashoffset` is `0px`.
- **Sheet:** sampled from `translateY(12px)` to `none` by 248ms.
- **Audio:** `context: "none"` on load; after a trusted click on `Replay the moment`, the context
  is `"running"`, with no errors. The cue is synthesized, not fetched.
- **Audio blocked:** with `AudioContext` overridden to throw, the tick and sheet still reached the
  final state, `context` stayed `"none"`, and there were no console errors or exceptions.
- **Completion:** one circle filled at 152ms, six at 452ms; the streak count peaked at `1.0989` at
  802ms and returned to `1` by 952ms; final state all six filled, transform none.
- **Reduced motion:** tick `0px`, sheet `none`, no running animations, rail all filled, sound still
  running.
- **Mute:** all three toggles report `aria-pressed="false"` after one is pressed.
- **Fonts:** the two Google Fonts load over HTTP. From `file://`, Chrome may fall back to
  Georgia/system sans; the page is intended to be served like the other design pages.

The prototype does not touch the Stitch docs, the app source, or git.

## 10. What is deliberately absent

No negative sound, no error chime, no confetti, no fireworks, no camera shutter, no mascot, no
full-screen answer takeover, no sound on load, no looping cue, no second gold action, and no
XP/coin/chest. The in-card `Continue` and `See my summary` replay their moment in this specimen; in
production they navigate. `Hear it again` replays the cue here; in production it replays the tutor's
sentence.
