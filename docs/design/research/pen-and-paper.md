# Pen and paper: the recitation question as a notebook page

Status: design exploration, 10 Dec 2026. Branch `design/foundation`.
File: `app/public/design/pen-and-paper.html` (self-contained, no external requests).
Scope: L2 Listening and L3 Partial feedback at 390×844, plus L2 at 1440 in the 640px column.
This changes no flow, question, grading, or copy. The microphone dock and the Senpai companion
are separate specs and are copied, not restyled.

Reference: `docs/design/stitch/student-screens.md` (L2, L3), `docs/design/research/senpai-mascot-spec.md`,
and the Marigold & Ink tokens. The page ground is plain `paper`; the page texture/ruling is another
exploration. The only ruling here belongs to the answer area.

**Job.** Put one question on a sheet the child can write on, keep the six-question progress in the
sheet's margin, and leave the mic and the one gold action exactly where the deck puts them.

**The idea.** The card is a sheet of paper. The answer is the ruled part of the sheet. The words are
written on it in the serif. The only pen mark is a 2px ink underline that draws under the words the
child should say next.

## What changes, element by element

| Element | Before | Here | Why |
|---|---|---|---|
| **Question card** | A rounded surface card holding label, prompt, cue, transcript and status. | One sheet of surface, 20px radius, 1px hairline, no shadow. The sheet holds the rail in its top margin, then the prompt, the cue, the ruled answer area and the count/feedback. The chapter name moves to the app bar. | The card is the page; the sheet gets the space the answer needs. No second card, no nested well. |
| **Numbered rail** | Six 24px circles above the card, with a separate `Question 3 of 6` line. | The same six numbered circles in the sheet's top margin, 8px apart, with `Question 3 of 6` at the right margin. Done: jade fill, surface number. Current: surface fill, 2px jade ring (inset shadow), ink number. Partial (L3): mustard fill, 2px jade ring, ink number. Unasked: 1px hairline, muted number. | It stays a numbered rail. The margin placement makes it marginalia rather than a progress widget. The percentage is never inside a circle. |
| **Answer area** | A transcript block or answer zone inside the card. | Ruled like a notebook: 3 rules at 390 (4 at desktop), 1px ink at 14%, spaced 1.8em of the strip size. The live transcript (L2) and the expected-answer strip (L3) use the same area. | One writing surface for both states; the strip is not a new component in feedback. |
| **Word strip** | A line of coloured words with underlines. | The serif sentence sits on the rules. Said prefix: jade. Next words: ink. Remaining: muted with a 1px dashed guide underline. The 2px ink pen rule draws under the next words. Waiting state: the page is empty; no model words are shown before the attempt; `0 of 10 words`. | The strip looks written in ink, not assembled from chips. Withholding the model before the attempt keeps L2 a recall task, not a read-aloud. |
| **Feedback** | Percentage + word count + actions, often as a row of chips. | The question stays at the top at 24px. The strip is the sentence. The status is `You have 7 of 10 words.` then `Next: "that captures".` The coverage is `70%` in a mustard chip with ink text, then `One more pass` in ink-soft. | One reading path: what you said, what is next, how far. No score, no cross, no red, no key-point chips. |
| **Primary action** | Gold action inside the dock. | Only L3 has gold: `Show the words`, full width, 48px, 13px radius, ink label, 3px `#7A4E00` ledge, 90/220 press. L2 has no gold button: its one action is the mic, and the mic is never marigold. The one-gold budget for the pair is spent on L3. | Adding a gold control to L2 would create a second stop/continue control or jump to the model before an attempt. Both break the L2 contract. |
| **Mic dock + Senpai** | 72px kokeshi, one label, two or three text links. | Unchanged. Same SVG geometry, same ring/eyes/mouth, same one-toggle contract, same brick listening ring. The dock sits on paper, not in a card. The gold collar pin is the mascot's authored identity, not an action. | Separate spec. The mic is the L2 primary action; it is never gold. |
| **App bar** | Close, `3 of 6`, sound. | Close, chapter name, sound. The count lives in the sheet margin. | The shared app bar allows the chapter or the count; the margin already carries `Question 3 of 6`, so the bar carries the missing context. |
| **Board** | — | Two 390×844 specimens side by side, one 1440×900 desktop specimen below, plain paper. | Inspection only. No product chrome on the board and no gold outside the screens. |

## What must not change

- **The loop.** No new step, no `Next question` on feedback, no gold on Listening, no
  `Show the words` before an attempt. L2 exits to L3/L4/L5/L6 as specified.
- **The mic contract.** One toggle. No second stop control, no `Tap to stop` text, no marigold mic.
  The listening ring, the brick label and the state-dependent accessible name carry the state.
- **The colours.** Jade = progress/landed; mustard = 50–99% partial; brick = recording/error; gold =
  the one primary action. No new hue. The gold pin on Senpai is the only gold on the mic, and it is
  the character's authored identity.
- **The rail.** Six numbered circles, 2px jade ring on the current one. It never becomes dots, stars,
  a progress ring, or a lock. The percentage never sits inside a circle.
- **The strip semantics.** Said words in order in jade; next words in ink; remaining muted and dashed;
  question stays visible; no score, no cross, no red, no idea/key-point chips on the child screen.
- **Sizes and access.** 44px targets; 2px ink focus ring with a 3px offset; 320px without horizontal
  overflow; no external assets; reduced motion keeps the final state.
- **Senpai's geometry.** The SVG is copied from `senpai-mascot.html`; do not redraw, recentre or
  restyle the character for this screen.
- **The exact question and strip words.** `What is chlorophyll?`; `Chlorophyll is the green pigment
  in leaves` (said), `that captures` (next), `sunlight` (left).

## The ruled answer area

The implementation is a repeating gradient tied to the strip's line box, not a stack of borders:

```css
.writing {
  font-size: 19px;                 /* 17 at 320, 21 at desktop */
  --rule: 1.8em;                   /* 34.2px at 19px */
  min-height: calc(var(--rule) * 3);
  background-image: repeating-linear-gradient(
    to bottom,
    transparent 0,
    transparent calc(var(--rule) - 1px),
    var(--line) calc(var(--rule) - 1px),
    var(--line) var(--rule)
  );
}
.strip { font-family: var(--serif); line-height: 1.8; }
.strip span {
  background-color: var(--surface);
  -webkit-box-decoration-break: clone;
  box-decoration-break: clone;
}
```

**Why it does not cross the text.** At 19px/1.8 the line box is 34.2px. The half-leading is 7.6px,
the baseline sits about 21.8px down, the descender bottom about 26.6px, and the rule is painted at
33.2–34.2px: roughly 6.6px of clearance. At 17px the clearance is about 5.8px; at 21px about 7.4px.
The rule is in the leading, below the glyphs. The surface background on every word is the second
guard: if a fallback font has deeper descenders, the rule is masked behind the glyph rather than
struck through it. `box-decoration-break: clone` keeps the guard on every wrapped fragment.

**Why the rule is em-based.** It tracks the strip at 390, 320 and the 640 column, and it tracks a
text-only zoom so the writing lines stay with the words. The stage is the only scroll container; the
dock stays pinned.

**Why not per-row borders.** A fixed row height breaks when the sentence wraps to three lines. The
gradient follows `line-height`, so the strip can grow and the page grows with it.

**The one pen mark.**

```css
.strip .next {
  background-image: linear-gradient(var(--ink), var(--ink));
  background-repeat: no-repeat;
  background-position: left bottom;
  background-size: 0 2px;
  padding-bottom: 2px;
  animation: pen-draw 420ms var(--ease-out) 120ms both;
}
@keyframes pen-draw { to { background-size: 100% 2px; } }
```

This is the only 2px ink underline on the answer area. The 1px ruling is the paper; the 1px dashed
guide is the "still to say" mark; the 1px link underlines belong to controls. `background-size`
animates per inline fragment, so a wrapped phrase gets the underline on each line. `text-decoration`
cannot animate its width; an SVG path would need JavaScript and the phrase's geometry. The motion
is the system's 420ms swipe token with the same ease-out, one time on feedback entry.

## Contrast

Measured with WCAG 2.x relative luminance on the token pairs in the file. The sheet ground is
`surface #FFFDF7`; the dock and board ground is `paper #F6EFDF`. "Text" means the ratio is for type;
"not text" is a structural or redundant mark.

| Use | Pair | Ratio | Reading |
|---|---|---|---|
| Prompt, strip ink, next cue, feedback bold, current rail number, text links, mic label, dock links, icons, board title and labels | ink on surface / paper | **16.93:1 / 15.03:1** | AAA |
| App bar title, feedback sentence, `One more pass`, board lede | ink-soft on paper / surface | **9.87:1 / 11.11:1** | AAA |
| Page cue, count, rail meta, spec notes, spec sizes, board kicker | muted on surface / paper | **6.76:1 / 6.00:1** | AA |
| Said words | jade on surface / paper | **6.19:1 / 5.49:1** | AA |
| `Listening` label (the dot is non-text) | brick on paper | **4.97:1** | AA normal text |
| Done rail number | surface on jade | **6.19:1** | AA |
| Partial rail number, `70%` chip | ink on partial `#C98A00` | **5.84:1** | AA |
| `Show the words` label | ink on gold | **9.11:1** | AAA |
| Focus ring | ink on paper / surface | **15.03:1 / 16.93:1** | visible |
| Mustard as text | partial on surface | **2.90:1** | **not used anywhere** |
| Gold as text | gold on paper | **1.65:1** | **not used anywhere** |

Non-text marks, stated so no one assumes they are text-safe:

| Mark | Pair | Ratio | Note |
|---|---|---|---|
| Ruling | `rgba(28,27,24,.14)` on surface | **1.33:1** | Texture in the leading, never under a glyph. |
| Link underline at rest | `rgba(28,27,24,.32)` on surface | **2.02:1** | The link text is 16.93; the underline is an affordance. |
| Dashed guide under remaining words | `rgba(28,27,24,.34)` on surface | **2.13:1** | Redundant: muted words plus the `Next:` copy say the same. |
| 2px jade ring on the partial node | jade on partial | **2.13:1** | The ring's outer edge against surface is **6.19:1**; the ink number inside is **5.84:1**. The fill is not the only signal. |
| Partial node / chip fill | partial on surface | **2.90:1** | Just under 3:1. The ink number and the `70%` text carry the meaning; test on a dim screen. |
| Button ledge | `#7A4E00` on gold | **3.81:1** | Depth cue only; the label is 9.11:1. |

The rule "mustard is never text" is enforced by the chip: the mustard is a **fill**, the `70%` inside
is ink. If a future edit needs mustard text, it fails 4.5:1 and must not ship.

## Reduced motion

`prefers-reduced-motion: reduce`:

- **The pen** has no animation and holds `background-size: 100% 2px`; the underline is fully drawn.
- **The mascot** has no animations or transitions. The listening ring holds its `.7` opacity, the
  eyes stay wide, the mouth oval, the book lowered; the idle breath, book rise, lens sweep and ring
  pulse are off. The mascot spec's reduced-motion pose is the authority.
- The gold press translate is off; the focus ring, labels and copy are unchanged.
- No state is carried by motion. The ring, the fill, the label, the percentage and the words carry
  every state.

There is one motion sentence on this surface: the pen draws under the next words when feedback
lands. No loop, no confetti, no card flight, no second celebration.

## Verification

Headless Chromium (Playwright 1.65, headless shell 1255), loaded over `file://`.

| View | Result |
|---|---|
| 1440×1000 | `document.scrollWidth` 1440; both specimens 390×844; desktop frame 1440×900; 0 console errors; 0 non-`file:`/`data:` requests. |
| 390×900 | `document.scrollWidth` 390; no element crosses the viewport; the two specimens 390×844. |
| 320×700 | `document.scrollWidth` 320; no offenders; screens 320×844; stage 590/582, sheet 263/296, dock 204/212; no internal clipping, no horizontal scroll. Rail 20px, prompt 24px, strip 17px, gold 46px, links wrap. |
| Reduced motion | `.next` → `background-size: 100% 2px`, `animation-name: none`; no mascot animation names. |
| Focus | Gold button computed outline `2px solid #1C1B18`, offset `3px`, visible on the paper. |

Not verified in this pass: real iOS/Android, VoiceOver/TalkBack, text-only 200% (supported by the
em-based rule and the stage scroll, not screenshotted), a dim screen, and long answers beyond the
three-line strip. The audit script does not scan HTML; manual hard-ban review: no emoji, no
`Sparkles`, no raw hex in markup, one gold action on feedback, no external assets.

## Copy and data

- The source spec pairs `7 of 10 words` with `69%`. 7/10 is 70%. This file uses **70%**. If the
  grading engine's coverage is weighted rather than a word count, keep its number and drop the word
  count from the same view; never show two numbers that disagree.
- `0 of 10 words` is the zero state of the same counter (the spec defines it for zero words). It is
  on the waiting page so the strip has a measure before the first word.
- The app bar now carries the chapter, not `3 of 6`. The count is in the margin. This is a placement,
  not new copy; the shared app bar allows either.
- Fonts: the file declares the live stacks (Crimson Pro, Nunito) but embeds no font files, per the
  no-external-requests rule. The screenshots use Iowan/Palatino and the system sans. Re-check the
  strip's 1.8 line-height if a Crimson Pro build changes the baseline; the rule clearance is 5.8px
  at the 320 size, which is the tightest case.

## Three biggest risks

1. **The page reads as a worksheet, not a conversation.** Ruled lines, a numbered rail and
   `0 of 10 words` can feel like a test. That is the one thing the product promises not to be. There
   is no score, no timer, no red, and the mic is the action — but the material itself still says
   "school". Test with children. If it reads as an exam, remove one rule, drop the count, or lighten
   the ruling. Do not add a score to balance it.
2. **Mustard is at the edge of the contrast floor.** `#C98A00` is 2.90:1 on the sheet and 2.13:1
   against jade. The partial node and the `70%` chip rely on the ink number (5.84:1) and the ring's
   outer edge (6.19:1); the fill is a redundant cue. On a dim screen or for a low-vision reader the
   mustard disc can lose its edge. Never set mustard as text. Test the node at arm's length; if it
   disappears, add a 1px ink hairline (no new hue) or put the percentage beside the node, not inside.
3. **The one-gold rule collides with the L2 spec.** Listening has no gold action because its one
   action is the mic and the mic is never marigold; a gold button there would be a second stop or a
   jump to the model before an attempt. If the pair is read as "one gold per screen" rather than
   "one gold action per screen where there is a button action", Listening will look under-actioned.
   Confirm the reading before implementation. Do not add `Show the words` to Listening.

## What was removed

- **The 44px pen stub at rest.** A short 2px mark on the empty first rule read as a progress bar, not
  a pen. The pen now appears only when there is a next word to underline.
- **The page margin line, page number and date.** Page texture belongs to another exploration; the
  numbered rail is the only marginalia this surface needs.
- **The duplicate `3 of 6` in the app bar.** The sheet margin carries it; the bar carries the chapter.
- **The model words before the attempt.** Showing the expected sentence while the child is listening
  turns recall into read-aloud. The waiting strip is empty on purpose.

The blank third/fourth rule is not an accessory: it is the space the answer goes. The page has no
tape, torn edge, doodle, second gold, or second pen mark.
