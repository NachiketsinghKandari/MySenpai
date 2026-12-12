# Senpai mascot mechanics

Status: research note, 9 Dec 2026. Branch `design/foundation`.
Scope: how expressive dot/blob companions are built, which techniques fit a 72–96px mic control in a
React web app and a mobile web view, and what a calm "Senpai" companion would need to show listening,
checking, speaking, mic-off, and error without a second stop button.
Not code, not a route change, not an approved design. No Stitch output was produced.

Authority: `docs/design/foundation-brief.md` (Marigold & Ink tokens), `docs/design/stitch/stitch-global.md`
§2.16 (the mic state table), and `interface-craft`. This note records evidence; it does not overrule
the contract.

---

## 0. The contract conflict, stated first

The current foundation says two things that this request pushes against:

- `stitch-global.md` §3: "no green, no owl or mascot".
- `foundation-brief.md`: "No emoji, gradients, glassmorphism, blobs, or decorative illustration."

The request is for a small companion called Senpai, replacing the plain mic. That is a **functional
control**, not a decorative illustration, but it is still a character and it is still blob-shaped.
It cannot be waved through as "just a mic icon". The honest options are:

| Option | What changes | Verdict |
|---|---|---|
| A. Keep the plain 72px orb | Nothing | Safe, but does not answer the request |
| B. An **ink-drop seal** that is the mic control | §2.16 gains a face; §3's "no mascot" gets one named exception | Recommended |
| C. A full character with limbs, outfits, reactions | A new brand surface, multiple screens, a contract rewrite | Reject for now |

**Recommendation: B, with a hard boundary.** Senpai is a single 72px ink-drop/seal that lives only in
the recitation dock and only where the mic already is. It has two eyes, one short mouth line, no
limbs, no clothes, no props, no name label, no second appearance on home or report. It is the control,
not a companion that follows the child around. The design test is: remove the face and the mic still
works; add the face and the state is easier to read. If the face is carrying the interaction, it has
become a toy.

That still needs an explicit product-owner decision, because §3 currently says no mascot. This note
does not make that decision.

---

## 1. What makes dot/blob companions feel alive

### 1.1 The aliveness checklist

Across Dot, Muse/Jolly, Finch, Duolingo, and the smaller Rive/Lottie mascots below, the same seven
ingredients recur. None of them is "more detail".

| Ingredient | What it actually is | Fits a 72px calm mascot? |
|---|---|---|
| **Eyes** | Two high-contrast shapes that read at 24px. The catchlight is often the difference between "alive" and "button". | Yes. Two 4–5px eyes, one 1.2px catchlight each. |
| **Blink timing** | A fast close (90–160ms), every 3–7s, irregular, sometimes doubled. Synchronised blinking across instances reads as a bug. | Yes. One CSS blink, randomised delay. |
| **Breathing** | A slow scale or bob, 3–5s per cycle, 1–2% amplitude. It is felt, not seen. | Yes. 3.8s, 1.5% scale. |
| **Squash and stretch** | 1–2% deformation at rest; 4–8% on tap or landing. Volume is preserved. | Yes, on press and state change only. |
| **Anticipation** | A small wind-up before a move: a 1–2px dip before a hop, a 2° lean before listening. | Yes. One 120ms anticipation frame. |
| **Reaction to voice** | Amplitude drives body scale, ring, or waveform; it stops when the child stops. | Yes. AnalyserNode RMS, gated and smoothed. |
| **Idle micro-movements** | A rare glance, weight shift, or brow move every 6–12s. Not a continuous loop. | Yes. One glance every 8–12s, then settle. |
| **Gaze** | Eyes lead the body. A 2–3px eye shift reads as attention; a 2° head/body lean sells it. | Yes, but no cursor tracking. Gaze returns to the child. |

Two secondary rules matter as much as the list:

1. **Timing is the character.** Linear motion reads robotic. Every transition needs ease-in-out or a
   spring; the blink is the only near-linear, fast move.
2. **Stillness is a state.** The most "alive" companions are quiet most of the time. Constant motion
   reads as a loading spinner, not a presence.

### 1.2 Dot by New Computer: aliveness without a face

Dot (New Computer, 2024–2025) is the strongest evidence that a companion does not need a face. Its
mark is two soft black lobes, almost a broken yin-yang, with a faint warm edge. The same mark is the
app icon, the loading state, and the "Dot is reflecting" state: centred, symmetric, softly pulsing.
There are no eyes, no mouth, and no limbs.

What makes it feel alive:

- **Organic edges.** The lobes are not geometric circles; the soft, slightly irregular boundary reads
  as a material rather than an icon.
- **Relationship, not detail.** The two lobes lean toward and away from each other; the negative space
  between them is the face. The motion is in the gap.
- **One continuous presence.** The mark is the brand, the loader, and the thinking indicator. Nothing
  else on screen competes with it.
- **Craft in the transitions.** The design review of Dot notes "thoughtful flourishes for each
  element" and a launch animation that gives "a strong sense of the details". The aliveness is in the
  choreography of the whole screen, not one loop.

Limits: a faceless mark cannot say "listening" versus "checking" by itself. Dot relies on copy and
context. For MySenpai, the face is what lets a child read the state at 72px without reading; the
abstract mark is the fallback for "checking".

Sources: `diklein.com/writing/on-the-design-of-dot`; `screensdesign.com/apps/dot-living-history`
(loading and "reflecting" screens); `ai.engineer/orgs/new-computer` (Dot wound down in September 2025).

### 1.3 Muse / Jolly: legibility at 24px, and the toy trap

Meta's Muse agent (September 2026) ships with Jolly, a cream, furry, rosy-cheeked blob with beady eyes
and a small smile. It is the most mainstream recent example of a "cute little guy" as an AI presence.

What transfers:

- **One stable face plate.** Jolly's eyes and mouth stay readable from 72px down to 24px. The body can
  change costume; the face grammar does not. This is the single most useful lesson for a 72px control.
- **Presence as information.** Jolly has distinct idle, working, connecting, making, waiting, and
  milestone states. The status is legible from the pose before the label is read.
- **The face is the status indicator.** It sits at the top of the app while work happens, so the child
  does not need a progress spinner plus a character.

What does not transfer:

- **Plush material.** Fur, blush, 3D shading, and a toothless grin read as a toy. MySenpai is a
  teacher-led school product; the mascot must read as a mark on paper, not a stuffed animal.
- **Constant cuteness.** Jolly is designed to be the centre of attention. A 72px mic that is always
  smiling competes with the question. The resting face should be neutral, not happy.
- **The child-like appeal on an adult product.** Meta drew criticism for a design that looks like a
  children's toy on an adults-only agent. MySenpai is for children, so the risk is the reverse: the
  character must not infantalise a Class 7 student.

Sources: Axios, "Meta gives Muse an adorable mascot amid AI doomerism" (25 Sep 2026); NBC News,
"It's cute. It's cuddly. And it wants your data." (24 Sep 2026); NikDesign, "Project Jolly" (22 Oct
2026), which documents the 72/52/36/24px legibility test and the six states.

### 1.4 Finch: calm presence, small reactions

Finch is a self-care app built around a bird. Its animation language is the closest to what MySenpai
needs: small, non-judgemental, tied to the child's action.

Observed behaviour:

- The bird **tilts its head and blinks to mirror listening**.
- **Idle preening and looking around** make it feel alive while the user thinks, without demanding a
  response.
- **Petting has haptic weight**; the reaction is a small physical acknowledgement, not a celebration.
- The palette and pacing are calm; the bird perks up when a goal is completed, then settles.

The lesson is not "copy the bird". It is: **one reaction per user action, then rest.** Finch never
runs a permanent dance loop.

Source: `sophiepilley.com/post/the-magic-of-finch-where-self-care-meets-enchanted-design` (design
analysis; not an official Finch source).

### 1.5 Duolingo: the layered state machine

Duolingo is the strongest reference for **speaking** and for **layered idle**. Its characters are
built in Rive with two systems running at once: the body/pose state machine and a separate mouth/viseme
system. The body has idle breathing, blinking, eye darts, head nods, brow moves, and correct/wrong
reactions; the mouth has 20+ shapes per character. The character can blink while talking, stop when
the learner interrupts, and react to the result.

The transferable structure, not the art:

- **Layered states.** Idle (breath + blink + gaze) runs underneath every other state. Listening,
  checking, and speaking are additive layers, not replacements.
- **Interruptibility.** Speaking stops the moment the child speaks. The face should not keep talking
  over them.
- **One state machine, many states.** The same asset handles all states; there is no per-state GIF.
- **Reaction, not punishment.** Duolingo's wrong-answer reaction is a pose, not a red face. MySenpai
  should soften it further: concern, not disappointment.

At 72px, do not copy lip-sync. A 2–3px mouth line that opens in 3 steps is enough; visemes are
invisible at this size and add cost.

Sources: `blog.duolingo.com/world-character-visemes/` (official, 10 Nov 2022);
`rive.app/blog/creative-technologists-duolingo-s-solution-to-the-designer-to-developer-handoff`.

### 1.6 Smaller mascots worth stealing from

| Example | What it proves | Licence / note |
|---|---|---|
| **Tilo** (BuenHogar, Rive) | One `.riv`, four idle variants, separate blink and breathing layers, five emotional states, eye tracking and head tilt driven by `mouseX/mouseY`. Shape, posture, and colour blend between states. | Case study on Contra; not a reusable asset. |
| **Uko** (open-source stickman) | Nine interface states (welcome, loading, success, error, empty, sleep), "breathes, blinks, reacts to touch". | MIT; `github.com/hoshuko/uko-mascot`. |
| **Thinking Orbs** (Jakub Antalik) | Nine named states (`working`, `searching`, `solving`, `listening`, `connecting`, `weaving`, `composing`, `breathing`, `shaping`) with morph transitions between them. | MIT npm package `morphing-orbs`; SVG renderer. |
| **Inflating blob** (Rive marketplace) | A blob with eyes, cursor tracking, squash and stretch, and a jiggly idle. | CC BY; `rive.app/marketplace/8279-15838-inflating-blob/`. |

The naming is useful: "listening", "checking", "speaking" are states, not animations. A state can
contain several layers.

---

## 2. Technical approaches for a 72–96px React element

### 2.1 Comparison

| Approach | Weight | Runtime | 60fps at 72px | Offline | Interactivity | Verdict |
|---|---|---|---|---|---|---|
| **Layered inline SVG + CSS keyframes** | 0 KB extra (markup), ~1–2 KB JS driver | None | Yes, if only `transform`/`opacity` animate | Yes | State classes + a tiny rAF loop | **Use this** |
| SVG path morph (`d` animation) | Small | None | Paint-bound; can jank | Yes | Hard to interrupt | Avoid for critical states |
| Gooey SVG filter (`feGaussianBlur` + `feColorMatrix`) | Small | None | Filter re-rasterises when content moves | Yes | One-shot only | Use once, not per frame |
| CSS `border-radius` morph | Small | None | Paint-bound; looks liquid | Yes | Easy | Secondary squash only |
| Canvas 2D | ~2–5 KB | None | Yes at 96px | Yes | Full control | Not needed |
| WebGL | 30–100 KB+ | None | Yes, but overkill | Yes | Full control | No |
| Rive | 5–50 KB `.riv` + ~150 KB JS + ~250 KB WASM | Rive runtime (MIT) | Yes | Yes, if self-hosted | Excellent state machine | Overkill for one element |
| Lottie / dotLottie | 7–550 KB JSON + 50–250 KB player | Lottie player | Usually, but state logic is weaker | Yes, if self-hosted | Limited without extra code | Overkill; illustration-first |

The decisive constraints are "no external runtime if avoidable" and "works offline". Rive and Lottie
both fail the first; they can be made to pass the second, but only by shipping and caching a runtime
for a single 72px control. The CSS/SVG route passes both with no new dependency.

### 2.2 Why layered SVG wins at this size

- **Separation of parts.** The body, shade, eyes, mouth, and ring are separate elements. The eyes can
  blink without touching the body; the body can breathe without moving the eyes; the ring can pulse
  without moving either.
- **Transform-only animation.** `transform` and `opacity` are the two properties that can run on the
  compositor. web.dev's animation guide is explicit: avoid properties that trigger layout or paint if
  you need smooth animation. Breathing, blinking, leaning, and squash are all transforms.
- **Crisp at any DPR.** SVG stays sharp on a 3x phone; a 72px PNG does not.
- **Accessible by construction.** The SVG is `aria-hidden`; the button carries the label and state.
- **No load state.** Inline SVG is in the first paint. There is no flash of an empty orb while a
  runtime loads.

### 2.3 What to avoid, and why

**SVG path morphing.** The CSS `d` property is still marked "limited availability" on MDN, and
animation only works when the two paths have the same number and type of commands. A five-state blob
would need five carefully matched paths, plus a fallback for browsers that do not animate `d`. The
payoff is a slightly more organic squash that a `transform: scale()` already sells at 72px. Not worth
the risk.

**Continuous gooey filters.** The metaball recipe (blur, then crank the alpha channel with
`feColorMatrix`) is reliable for merging shapes, but a filter on an element whose children move every
frame forces the filter to re-rasterise. At 72px the absolute cost is small, but it is pure waste for
a shape that is already a single path. Use the filter once, on a state transition, or not at all.

**Ambient `border-radius` morphing.** It is the classic "blob" look: four values per corner, animated
over 8s. It paints on every frame and it reads as the generic AI blob that the foundation brief
explicitly bans. A 1–2% squash on press gives the same organic feel with none of the cost.

**Canvas/WebGL.** A 72px control does not need a render loop, a WebGL context, or a DPR-aware canvas.
The exception is a particle ring, which is a different (and louder) design.

**Rive/Lottie for this element.** Both are good tools with real strengths: Rive's state machine is the
best interactive-character runtime, and Lottie has the widest ecosystem. But the Rive web runtime is
roughly 150 KB of JS plus a ~250 KB WASM payload; Lottie players are in the same order of magnitude.
For one 72px control with five states, that is more runtime than product. Revisit Rive only if Senpai
grows into a full character with many expressions and a designer-owned rig.

### 2.4 The recommended build

```
<button class="senpai" data-state="idle" aria-pressed="false" aria-label="Tap to answer">
  <span class="senpai-ring" aria-hidden="true"></span>
  <svg class="senpai-art" viewBox="0 0 96 96" aria-hidden="true">
    <g class="senpai-voice">          <!-- amplitude scale -->
      <g class="senpai-body">         <!-- breathing, lean, squash -->
        <path class="senpai-drop" />  <!-- ink drop / seal body -->
        <path class="senpai-shade" /> <!-- one darker crescent, token-derived -->
        <g class="senpai-face">
          <ellipse class="senpai-eye" cx="38" cy="45" rx="4.2" ry="5.4" />
          <ellipse class="senpai-eye" cx="58" cy="45" rx="4.2" ry="5.4" />
          <path class="senpai-mouth" d="M44 59 Q48 61.5 52 59" />
        </g>
      </g>
    </g>
  </svg>
</button>
```

Three nested groups, three jobs:

1. `.senpai-voice` gets `transform: scale(calc(1 + var(--voice) * .06))` from the audio loop.
2. `.senpai-body` gets the 3.8s breathing keyframes and the 2° lean per state.
3. `.senpai-face` gets the blink, the 2px eye shift, and the mouth line.

Do not put all three transforms on one element; they will overwrite each other. Nesting is the whole
trick.

### 2.5 Performance rules

- Animate `transform` and `opacity` only. Do not animate `width`, `height`, `top`, `left`, `filter`,
  `box-shadow`, or `border-radius` in a loop.
- Use `transform-box: fill-box; transform-origin: center;` on SVG groups so scaling and blinking
  behave predictably.
- Do not add `will-change` permanently. Add it for the 300ms around a state change, then remove it.
- Run the amplitude loop at ~30fps, not 60. The body is slow; 30fps is invisible and halves the work.
- Pause all loops when the tab is hidden (`visibilitychange`) and when the mascot is off-screen
  (`IntersectionObserver`). The recitation deck is the only place it lives, so off-screen is rare, but
  the sheet/overlay states exist.
- Keep the SVG under ~2 KB. No embedded fonts, no raster images, no filters in the base art.

---

## 3. Voice reactivity

### 3.1 The audio graph

```
MediaStream (getUserMedia)
  -> MediaStreamAudioSourceNode
    -> AnalyserNode          (fftSize 1024, smoothing 0.6)
      -> (nowhere)           (do NOT connect to destination: no echo)
```

The analyser is a tap, not a monitor. Connecting it to `audioContext.destination` makes the child hear
their own voice with latency.

### 3.2 The level loop

```ts
export function createLevelMeter(
  stream: MediaStream,
  onLevel: (value: number) => void,
): () => void {
  const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctx) return () => {};

  const ctx = new Ctx();
  const source = ctx.createMediaStreamSource(stream);
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 1024;
  analyser.smoothingTimeConstant = 0.6;
  source.connect(analyser);

  const data = new Float32Array(analyser.fftSize);
  let raf = 0;
  let smooth = 0;
  let last = 0;

  const tick = (now: number) => {
    raf = requestAnimationFrame(tick);
    if (now - last < 33) return; // ~30fps is enough for a slow body
    last = now;

    analyser.getFloatTimeDomainData(data);
    let sum = 0;
    for (let i = 0; i < data.length; i += 1) sum += data[i] * data[i];
    const rms = Math.sqrt(sum / data.length);

    // Noise gate: ignore room tone; expand the useful speech range.
    const gated = rms < 0.015 ? 0 : Math.min(1, (rms - 0.015) * 9);
    smooth += (gated - smooth) * 0.18;

    onLevel(smooth);
  };

  raf = requestAnimationFrame(tick);

  return () => {
    cancelAnimationFrame(raf);
    source.disconnect();
    analyser.disconnect();
    void ctx.close();
  };
}
```

Write the value to a CSS variable, not React state:

```ts
el.style.setProperty('--voice', level.toFixed(3));
```

```css
.senpai-voice {
  transform: scale(calc(1 + var(--voice, 0) * 0.06));
  transform-origin: 48px 64px;
  transition: transform 80ms linear;
}
```

At 6% maximum, a shout moves the body by ~4px at 72px. That is enough to feel responsive and not
enough to look like a music visualiser.

### 3.3 Fallbacks, in order

| Condition | What the child sees | What the code does |
|---|---|---|
| `navigator.mediaDevices` missing, or not HTTPS | Mic-off state, label "Mic off · Type instead" | Skip `getUserMedia`; open the typed answer path |
| Permission denied | Mic-off state, label "Mic off · Type instead" | Catch `NotAllowedError`; do not re-prompt on a loop |
| No audio track in the stream | Mic-off state after a 1.5s check | Stop tracks, close the context, show the typed path |
| `AudioContext` missing or suspended | Listening still works if the stream exists; no amplitude | `ctx.resume()` on the next tap; fall back to a static ring |
| Mic opens but is silent for 6s | Listening state + "I can't hear you yet" nudge | Do not switch to error; do not close the mic |
| Stream dies mid-turn | Error state, "Try again" | Stop tracks, close the context, keep the answer draft |

The rule: **never animate "listening" without a live stream.** A fake listening face is worse than an
honest mic-off face, because the child will keep talking to a dead control.

### 3.4 Platform notes

- `getUserMedia` requires HTTPS or `localhost`. A school tablet on a plain HTTP LAN will fail; the
  mic-off path must be a first-class state, not a console error.
- iOS Safari requires a user gesture to start or resume an `AudioContext`. Create it inside the tap
  handler, not on mount.
- Some Android WebViews and in-app browsers block microphone access entirely. Treat "unsupported" as
  a normal state.
- Stop every track and close the context on unmount and on route change. A live mic with no UI is a
  privacy bug, not a leak.
- If the server pipeline already owns the stream, tap the same `MediaStream` for the analyser; do not
  open a second `getUserMedia`.

Sources: MDN `AnalyserNode`; `jameshfisher.com/2021/01/18/measuring-audio-volume-in-javascript` (RMS
formula); `dev.to/arelvox/build-a-microphone-level-meter-in-javascript-with-the-web-audio-api-4p49`
(the "do not connect to destination" warning).

---

## 4. Accessibility and motion

### 4.1 Semantics

The mascot is a `<button>`, not a `<div>` with a click handler.

- `type="button"`.
- `aria-pressed` reflects whether the mic is live. A toggle is the honest role: tap to start, tap to
  stop.
- `aria-label` changes with the state: "Tap to answer", "Stop listening", "Checking your answer",
  "Senpai is reading", "Mic off. Type instead", "Try again".
- A visible label sits under the mascot on the same centre line. The label is the state; the face is
  the illustration of it. Do not rely on the face alone.
- A visually hidden `role="status" aria-live="polite"` announces state changes once. Do not put
  `aria-live` on the button; it will re-announce on every render.
- The live transcript, if present, stays a separate `aria-live="polite"` region. Two live regions
  updating at once will talk over each other; keep the mascot's announcements to state changes only.

### 4.2 Target and focus

- Visual size 72px; hit area at least 72px. If the reveal state shrinks it to 54px, the hit area stays
  44px minimum.
- Focus ring: 3px, 2px offset, 6px radius, in the ink or error role. It must be visible on paper,
  surface, and brick fill. Do not remove the outline.
- Keyboard: Enter/Space toggles; Escape stops listening if the state machine allows it. Focus stays on
  the mascot through listening → checking → speaking; do not move focus to the live region.
- The mascot is not a tab stop when it is not the active control (e.g. during the reveal card). The
  current code already sets `tabIndex={reveal ? -1 : 0}`; keep that.

### 4.3 Reduced motion

```css
@media (prefers-reduced-motion: reduce) {
  .senpai-body,
  .senpai-eye,
  .senpai-ring,
  .senpai-mouth {
    animation: none !important;
  }
  .senpai,
  .senpai-voice {
    transition: background-color 120ms linear, border-color 120ms linear, opacity 120ms linear;
  }
  .senpai-voice {
    transform: none !important;
  }
}
```

Under reduced motion:

- No breathing, no blink loop, no ring pulse, no amplitude scale, no lean.
- Keep the state colours, the label, and the live region.
- Use static poses: eyes open (idle/listening), eyes up (checking), mouth line (speaking), eyes closed
  (mic-off), eyes down + 2° tilt (error).
- A 120ms crossfade between poses is allowed; it is not "motion" in the vestibular sense.

### 4.4 WCAG and the pause problem

- **2.2.2 Pause, Stop, Hide (A).** A looping idle longer than 5s, shown alongside other content, needs
  a pause/stop/hide mechanism. `prefers-reduced-motion` honours the OS setting but does not satisfy
  2.2.2 for a user who has not set it. The app already plans a calm mode; use it as the explicit
  control. A "Calm motion" switch in settings that sets `data-calm="true"` and freezes the mascot is
  the cheapest conforming path.
- **2.3.1 Three Flashes or Below Threshold (A).** No more than three flashes per second. The mascot
  should never flash at all. The ring pulse is ≤0.5Hz and low-contrast; the blink is a small area
  (the eyes) and a low-contrast change.
- **2.3.3 Animation from Interactions (AAA).** Interaction-triggered motion can be disabled. The
  reduced-motion rules above cover it.
- **1.4.11 Non-text Contrast (AA).** The eyes, the ring, and the state fill need 3:1 against their
  surroundings. Ink eyes on surface are fine; a hairline ring at 1.5px may not be. Test the ring, not
  just the face.

### 4.5 Seizure and distraction risk for children

- No strobing, no rapid colour alternation, no high-contrast flashing ring. Brick is a state colour,
  not an alarm; keep it static.
- Blink at most once per 2s, typically every 3–7s. Do not blink in sync with the speaking mouth.
- The resting face is neutral. A permanent smile reads as a demand to be happy; a neutral face reads
  as attention.
- Settle after 8–12s of idle. The mascot should be still while the child thinks. A thinking child does
  not need a dancing orb.
- No cursor tracking. Eyes that follow the pointer feel demanding and can be distracting on a shared
  classroom device. A rare glance toward the card is enough.
- No sound from the mascot itself. The tutor's voice is the sound; the mascot is the face of the
  control. Sound is synthesized and never while the mic is open (existing rule).
- Pause when the tab is hidden. A background loop on a school tablet drains battery and can be seen by
  the next child.

---

## 5. Five reusable references

| # | Reference | Link | What to take | Licence / attribution |
|---|---|---|---|---|
| 1 | **CSS blob morph** — CSSTools border-radius guide | `csstools.io/blog/css-border-radius-guide` | The four-value `border-radius` blob and a 4-keyframe morph; use only as a one-shot squash, not an ambient loop. | Article © CSSTools; the CSS pattern is a short functional snippet, reimplement rather than copy the page. MDN's `border-radius` page is CC BY-SA 2.5 (code samples CC0) if a clean reference is needed. |
| 2 | **SVG eyes / blink** — Robert Crocker, "Blinky Face" | `robcrock.com/lab/blinky-face` | Two `<ellipse>` eyes; animate `ry` from 20 to 2 and back in 10% of a 2s cycle, wrapped in `prefers-reduced-motion: no-preference`. The simplest blink that works at 72px. | No licence stated on the lab page; the technique is a standard SVG/CSS pattern. Reimplement, do not copy the art. |
| 3 | **Gooey filter** — Animation Patterns, "Gooey Blob Metaball Filter" | `animationpatterns.art/animations/gooey-blob-metaball-filter` | `feGaussianBlur` → `feColorMatrix` alpha threshold; includes filter-region and performance gotchas. Use once on a merge/split, not per frame. | CC BY 4.0 (explicit on the page). Credit "Animation Patterns" if the filter is copied. |
| 4 | **Audio amplitude loop** — MDN `AnalyserNode` | `developer.mozilla.org/en-US/docs/Web/API/AnalyserNode` | The `createMediaStreamSource` → `createAnalyser` → `getFloatTimeDomainData` → RMS loop; pair with a noise gate and smoothing. | MDN content is CC BY-SA 2.5; MDN code samples are CC0. |
| 5 | **Rive mascot example** — "Inflating blob" | `rive.app/marketplace/8279-15838-inflating-blob/` | A blob with eyes, cursor tracking, squash/stretch, and a jiggly idle; the state/interaction vocabulary, not the art. | CC BY (Rive marketplace). Rive web runtimes are MIT; the `.riv` file is CC BY, so attribution is required if reused. |

Bonus, for the state machine rather than the art:

- **Tilo / BuenHogar** — one `.riv`, four idle variants, separate blink/breath layers, five emotional
  states, eye tracking. `contra.com/p/WNo2MA6O-buen-hogar-or-interactive-rive-mascot`.
- **Uko** — MIT, nine states, "breathes, blinks, reacts to touch". `github.com/hoshuko/uko-mascot`.
- **Thinking Orbs** — MIT, nine named states with morph transitions. `npm.im/morphing-orbs`.
- **LottieFiles mascot** — 43.7 KB dotLottie, Lottie Simple License (attribution encouraged, not
  required). `lottiefiles.com/free-animation/mascot-character-animation-LYIMaeGN56`.

---

## 6. Recommended Senpai state machine

The five requested states plus the resting state. All six live inside the same 72px button; no
separate stop button. The existing `stitch-global.md` §2.16 table is the base; this adds the face
behaviour and the references.

| State | Trigger | Face / body | Ring / fill | Visible label | Motion | Strongest reference |
|---|---|---|---|---|---|---|
| **Idle** | No turn; 800ms after a turn ends | Eyes open, neutral mouth, body upright | Surface, 1.5px ink ring | `Tap to answer` | 3.8s breath at 1.5%; blink every 3–7s; one glance every 8–12s, then settle | Finch (calm idle) + Dot (quiet presence) |
| **Listening** | Tap, or auto-listen | Eyes 5% wider, 2° lean toward the child, body follows voice | Brick fill or brick 2px ring; 5-bar waveform as a collar under the face | `Listening · tap to stop` | Amplitude scale ≤6%; ring pulse 2.4s; no blink while the child speaks? Keep a slow blink so it stays alive | Finch head tilt + Web Audio RMS |
| **Checking** | Turn stopped, answer submitted | Eyes up 2px, mouth flat, body still | Paper-deep, no ring | `Checking your answer…` | 1.2s opacity pulse on the ring only; no bounce; no mouth movement | Dot's "reflecting" two-lobe mark + Thinking Orbs `solving` |
| **Speaking** | Tutor audio playing | Mouth line opens 2–3px in 3 steps, 1° nod, eyes on the child | Surface, 2px jade ring | `Senpai is reading` | 180–260ms mouth steps; blink layered underneath; stop on barge-in | Duolingo Rive layered state machine |
| **Mic off** | Denied, unsupported, insecure context, no track | Eyes closed (two 1.2px lines), body settled, no lean | Surface, 1.5px brick ring | `Mic off · Type instead` | No loop; 120ms crossfade only | Jolly's 24px legibility + Uko `sleep` |
| **Error** | Stream failed, timeout, server error | Eyes down, 4° tilt, mouth a short flat line; no red face | Surface, 2px brick ring | `Try again` | One 180ms head shake, then still; no repeat | Uko `error` + Duolingo wrong-answer reaction, softened |

Rules that apply to every state:

- The label is always present and always the same words as the `aria-label` stem. The face never
  carries the state alone.
- The ring is the state colour; the face stays ink on surface. Do not fill the face with brick or
  jade.
- The stop affordance is a 10px square badge at the lower-right edge of the ring while listening, not
  a glyph on the face. It is inside the same button, so it is not a second action.
- No state transition is longer than 220ms except the breathing loop. The face should feel like it
  noticed, not like it performed.
- Checking and speaking are the only states allowed to run a loop longer than 5s; both have a text
  label and both stop when the turn ends.

### 6.1 Mapping to the current code

The current `RecitePage` already has the raw signals:

| Current signal | Mascot state |
|---|---|
| `micStatus === 'idle'` and `status === 'ready'` | Idle |
| `micStatus === 'listening'` | Listening |
| `status === 'thinking'` | Checking |
| `isSpeaking` / `status === 'speaking'` | Speaking |
| `micStatus === 'denied' \| 'unsupported'` | Mic off |
| `status === 'error'`, stream failure, timeout | Error |

The existing code deliberately keeps the mic open while listening for barge-in, and a second tap does
not stop the recording; it only retries permission. The requested "tap to stop" is a **product change**
to that behaviour, not a visual change. Two honest ways to implement it:

1. **End-of-turn tap.** Tap while listening sets a local `stopRequested` flag; the capture pipeline
   finishes the current utterance and moves to Checking. The audio graph stays open for barge-in until
   the turn actually ends.
2. **Hard stop.** Tap while listening stops the tracks immediately and moves to Checking. This is
   simpler to reason about but gives up barge-in for that turn.

Do not fake it in the UI. If the tap does not stop capture, the label must not say "tap to stop".

### 6.2 What the face should be, physically

A 72px ink drop with a flat fill and a 1px paper rim. Two eyes, 4.2 × 5.4px, 1.2px catchlights. A
2.5px mouth line, 8px wide, 2px lower than the eyes. One darker crescent at the lower-left, derived
from ink at 12% opacity, for weight. No gradient, no blush, no fur, no limbs, no outline thicker than
2px.

At 72px the eyes are the whole character. At 54px (the reveal dock), the mouth can disappear and the
eyes stay. At 44px, the eyes become two 3px dots and the state is carried by the ring and the label.

This is the "seal" reading: a stamp from the teacher's desk that has quietly come alive. It fits
Marigold & Ink because it is ink on paper, not a plush object.

---

## 7. Build order

1. **Static SVG, six poses.** No animation. Check the face at 72, 54, and 44px, on paper and surface,
   in grayscale.
2. **State classes + labels + live region.** The mascot must be complete before it moves. Test with
   reduced motion forced on.
3. **Breathing + irregular blink.** One CSS animation each, one JS scheduler for the blink delay.
   Verify no layout shift and no paint in DevTools' rendering panel.
4. **Press squash + anticipation.** 90ms down, 220ms release, 4–6% scale. One anticipation frame on
   state change.
5. **Voice amplitude.** AnalyserNode loop at 30fps, CSS variable, gate and smoothing. Test with a
   quiet room, a shout, and a fan.
6. **Fallbacks.** Denied, unsupported, insecure context, silent mic, stream death. Each gets a state,
   a label, and a typed path.
7. **QA.** 320px, 390px, 200% text, keyboard, screen reader, reduced motion, muted, iOS Safari, Android
   Chrome, offline. Check the ring contrast at 3:1.

Do not start with Rive, Lottie, or a gooey filter. Start with the still face. If the still face does
not read, no amount of motion will save it.

---

## 8. What not to do

- Do not add a second mascot on home, login, or report. One control, one place.
- Do not give it limbs, clothes, accessories, or a name badge.
- Do not make it smile by default. Neutral is attention; a smile is a demand.
- Do not lip-sync. At 72px it is invisible and it doubles the state logic.
- Do not track the cursor. It feels demanding and it is a distraction on a shared device.
- Do not use a continuous gooey filter, a `border-radius` morph loop, or a WebGL blob.
- Do not ship a Rive/Lottie runtime for one control unless the character grows beyond five states.
- Do not let the face be the only signal. The label, the ring, and the live region must all agree.
- Do not let the mascot loop forever without a calm-mode escape. WCAG 2.2.2 is Level A.

---

## Sources

- Dot: `diklein.com/writing/on-the-design-of-dot`; `screensdesign.com/apps/dot-living-history`;
  `ai.engineer/orgs/new-computer`; `producthunt.com/products/dot-3f3fdbab-5039-4dd7-9ae5-4303c4b11995`.
- Muse / Jolly: `axios.com/2026/09/25/ai-doom-meta-muse-mascot`;
  `nbcnews.com/tech/tech-news/meta-muse-ai-agent-response-animated-avatar-cute-rcna599736`;
  `businessinsider.com/meta-muse-jolly-ai-mascots-cuteness-2026-10`;
  `blog.nikdesign.ca/posts/project-jolly`; `laundry.studio/motion-design-branding/meta-muse`.
- Finch: `finchcare.com/about-finch`;
  `sophiepilley.com/post/the-magic-of-finch-where-self-care-meets-enchanted-design`.
- Duolingo: `blog.duolingo.com/world-character-visemes/`;
  `rive.app/blog/creative-technologists-duolingo-s-solution-to-the-designer-to-developer-handoff`;
  `rive.app/blog/duolingo-s-ai-powered-video-call-brings-lily-to-life`.
- Rive / Lottie: `rive.app/docs/runtimes/getting-started` (MIT);
  `github.com/rive-app/rive-wasm` (MIT); `rive.app/blog/rive-as-a-lottie-alternative`;
  `lottiefiles.com/page/license/`.
- Technical: `web.dev/articles/animations-guide`;
  `developer.mozilla.org/en-US/docs/Web/CSS/d`; `developer.mozilla.org/en-US/docs/Web/API/AnalyserNode`;
  `jameshfisher.com/2021/01/18/measuring-audio-volume-in-javascript`;
  `animationpatterns.art/animations/gooey-blob-metaball-filter` (CC BY 4.0);
  `robcrock.com/lab/blinky-face`;
  `kaomojikan.com/en/blog/eye-tracking-mascot-vanilla-svg`.
- Accessibility: WCAG 2.2.2, 2.3.1, 2.3.3; `charmotion.app/guides/accessible-animation-reduced-motion`;
  `motionspec.dev/blog/wcag-2-2-2-pause-stop-hide`.
- Small mascots: `contra.com/p/WNo2MA6O-buen-hogar-or-interactive-rive-mascot`;
  `github.com/hoshuko/uko-mascot` (MIT); `npm.im/morphing-orbs` (MIT);
  `rive.app/marketplace/8279-15838-inflating-blob/` (CC BY).
