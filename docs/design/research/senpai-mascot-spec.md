# Senpai: the Kokeshi Sensei mic companion

Status: **archived 10 Dec 2026.** The character is not used in the product for now: the
mic is a separate square control (`app/public/design/square-mic.html`,
`stitch-global.md` §2.16). This file and the prototype are kept as the design record.
Files: `app/public/design/senpai-mascot.html` and this spec.
Sources: `senpai-visual-directions.md` §4.1 and §6, the Marigold & Ink tokens, and the
existing one-toggle mic contract.

The mascot is now a kokeshi-inspired teacher, not an ink blob and not a daruma. A large round head
on a tapered paper body, a square seal base, round ink glasses, a short ink hair cap with a centre
part, a jade haori collar with one gold pin, and a small book. It is teacherly by silhouette: the
hair, glasses, collar, and base read before the book. The body is warm paper, not black. There is no
topknot, no kimono, no sleeves, no obi, and no forehead mark.

This is **kokeshi-inspired**, not an authentic kokeshi. Do not add costume details, kanji, floral
patterns, or a second prop. The seal base is the one shape that makes it belong to this product: it
is the foot and the teacher's stamp.

## Silhouette and proportions

`viewBox="0 0 120 120"`, used at 72px in the dock and 120px in the large demo. The 72px drawing is
65.4px tall and 38.4px wide at the head. The silhouette is about 3:5: the head is the widest mass,
the body tapers to a square seal, and there are no legs and no separate arms.

At 72px the scale is 0.6. Use `vector-effect="non-scaling-stroke"` for the 2px contour, the 2px
glasses, the 1.5px features, and the 1px collar line so they stay crisp at both sizes.

## Shape geometry

| Part | 120 viewBox | At 72px | Notes |
|---|---|---|---|
| Seal base | Rounded rect 34 × 14 at (43, 103), r 3 | 20 × 8 | Paper-deep fill, 2px ink keyline. The foot and the stamp pad. |
| Stamp face | Brick bar at the bottom of the base, 5 units tall | 3px | Rounded to the base corners. Brick is the stamp/recording role, never the body. |
| Body | `M40 66C44 64 76 64 80 66L74 101C73.6 103 72 104 70 104H50C48 104 46.4 103 46 101Z` | 24 wide at the top, 15.6 at the base | Paper-deep fill, 2px ink contour. No legs. |
| Head | Circle r 32 at (60, 40) | r 19.2 | Paper-deep fill, 2px ink contour. Large round head. |
| Face | Surface ellipse 29 × 29 at (60, 41), 1px `--line` edge | ~17.4 × 17.4 | Inset ~2px from the head. The face is warm and readable. |
| Hair | Solid ink cap, centre part, two short side locks | Cap, part, locks | No topknot. The cap is the second identity shape after the glasses. |
| Glasses | Two r 11.7 ink lenses at (46.7, 43.3) and (73.3, 43.3); 2px rims; 2px bridge | r 7, 14px across | The load-bearing teacher cue. No gold bridge. |
| Eyes | Two ink dots r 2.5 at (46.7, 45) and (73.3, 45) | 3px | Listening r 3.3 (4px); checking up 2 units; grading down 2; error right eye a 2.5 × 1 slit. |
| Brows | 8.3-unit ink strokes at y 30–31, 2px | 5px | Angled up 5° at the outer edge; above the frames. |
| Mouth | 6.7-unit ink line at (60, 56.5), 1.5px | 4px | Smile, flat, small oval, page, or frown by state. |
| Collar | Jade V: outer (46, 65) → (60, 83) → (74, 65); inner (51, 65) → (60, 75) → (69, 65) | 12 wide, 11 deep | 2px ink keyline. No kimono, no sleeves, no obi. |
| Collar pin | Gold dot r 2.5 at (60, 79) | 3px | The only gold in the default. Gold on jade 3.3:1. |
| Book | Rounded rect 17 × 13.5 at (66, 80), r 2; 2px ink; surface pages | 10.2 × 8.1 | Rests against the lower right body. Spine and page lines. |
| Stub hand | Paper circle r 2.2 with a 1.5px ink edge at (66, 87) | Omitted | 120px only; it holds the book's left edge. |
| Pencil | 19 × 3.2 gold shaft, paper band, paper-deep eraser, paper cone, ink lead | Omitted | 120px only, grading only. It is a prop, not a second character. |
| Jade tick | 7.6-unit path on the book, 2.5px | ~4.5px | The truthful result mark; jade on surface. |
| Listening ring | Ellipse rx 38, ry 55 at (60, 60), 2px brick | 2px | Behind the character. Opacity pulse only. |
| Voice ring | Same ellipse, 1.4px jade, `pathLength="300"`, dash 78 / 22 (three arcs) | 1.4px | Static; the page mouth opens. No rotation, no pulse. |
| Error ring | Same ellipse, 1.8px brick, `pathLength="300"`, one 20-unit gap, rotated −25° | 1.8px | Broken ring; static. |
| Check dots | Three ink dots r 3 at (60, 6), (29, 57), (91, 57) | ~1.8px | Orbit the head at 2.6s, outside the hair. |
| Off slash | Brick 2.8px, (78, 114) → (86, 106) | ~4.8px | At the base's lower right, outside the body. |
| Hit area | 120px drawing, 148–160px button | 72px drawing, 44px minimum | The SVG is decorative inside a labelled button. |

At 72px drop the stub hand and the grading pencil; keep the book and the tick. The glasses, hair,
collar, and base are the teacher read; the book is the warm prop. If the book is removed, the
character must still read as a teacher. The 32px survival set is base, head, hair, glasses, eyes.

## Palette roles

| Role | Token | Use |
|---|---|---|
| Paper | `#F6EFDF` | Page ground. |
| Paper-deep | `#EFE5D2` | Body, head, base, paper eraser. |
| Surface | `#FFFDF7` | Face, book pages, hair centre part. |
| Ink | `#1C1B18` | Contours, hair, glasses, brows, eyes, mouth, book lines. |
| Jade | `#2F6B4F` | Haori collar, voice ring, grading tick. |
| Gold | `#F2B134` | Collar pin (default); pencil shaft (grading only). |
| Brick | `#B3402E` | Stamp face, listening ring, error ring, mic-off slash. |
| Muted | `#5E5A50` | State notes on the page. |
| Line | `rgba(28,27,24,0.14)` | Face-panel edge and hairlines. |

No new accent. The previous daruma indigo token is removed. There is no marigold forehead dot and no
tilak in the default; the gold pin is the only gold. Gold is not a line system: the glasses bridge is
ink, the book edge is ink, and the pin sits on jade, not paper.

Contrast: ink on paper 13.8:1; ink on surface 16.9:1; jade on paper 5.5:1; brick on paper 5.0:1; gold
on jade 3.3:1; gold on paper 1.86:1 (never the only line). The paper body on the paper page is
1.07:1, so the 2px ink contour is the character. Do not remove the contour or replace it with a
shadow.

Brick is the stamp pad and the recording/error role; it never fills the body, face, collar, or book.
Jade is the only clothing area and the voice/tick; do not make the book jade. The base's brick face is
a stamp, not a body colour. The gold pin is decorative identity; no state depends on it.

## Seven states

| State | Face | Book | Ring or prop | Motion | Mic state |
|---|---|---|---|---|---|
| Idle | Eyes open, small smile | At rest | None | 4s breath from the base; book +1px; lens glint; blink 5–7s | rest |
| Listening | Eyes widen 1px, small oval mouth | Lowers 1px | 2px brick ring | Ring opacity pulse 1.2s; no bounce | listening |
| Checking | Pupils up, flat mouth | Still | Three ink dots orbit the head | 2.6s orbit | checking |
| Grading | Eyes down, small smile | Jade tick draws | Pencil at 120 only | Tick 0.4s at 0.9s; pencil in 0.3s | new, between checking and speaking |
| Speaking | Page mouth opens | Still | Jade three-arc ring | Page 1.9s; ring static; no bob | Mic speaking, renamed to Senpai |
| Mic off | Closed arc eyes, flat mouth | Still | Brick slash at the base | Collar dims to .4; no loop | mic off |
| Error | Right eye squints, small frown; body tilts −6° | Still | Broken brick ring | Static; no shake | error |

"Checking" is the wait for the answer to become words. "Grading" is the comparison with the
chapter's points. They are separate beats; never play both at once.

The pencil is the "taking out a pencil" prop; it can appear while grading is underway. The tick is the
claim: it appears only when at least one point has actually landed. No tick for a failed grade or a
missing grading event. If the API has no grading result, hold checking and go to speaking; do not fake
the tick. The prototype timers are illustrative only.

The rings and the base are not controls. The whole mascot is the one mic toggle; the base does not
stamp on click. The book is a prop, not an action.

## Motion and timings

| Motion | Timing | Detail |
|---|---|---|
| Idle breath | 4s, ease-in-out, infinite | Scale 1 → 1.015 from the base (60, 117). No translate, no bob, no sway. |
| Idle book | 4s, sync with the breath | Rises 1px at 72; returns. |
| Idle lens glint | 4s | A 1px glint crosses the left lens once per cycle; paper-deep for visibility on the surface face. |
| Idle blink | 5–7s, random; 120ms | Eye dots squash behind the fixed glasses. Hero only. |
| State change | 220ms ease-out | A 2px dip at 72, then settle. Not a bounce; a weighted stamp. |
| Listening ring | 1.2s, alternate | Opacity .4 → .9 only. No scale, no bounce. |
| Listening book | State change | Lowers 1px and holds. |
| Checking orbit | 2.6s, linear | Three dots around the head. |
| Grading tick | 0.4s at 0.9s, once | Draws on the book and holds. |
| Grading pencil | 0.3s at 0.1s, once, 120 only | Slides in from the right; no loop. |
| Speaking page | 1.9s, ease-in-out | Page mouth `scaleY .35 → 1`; the ring is static. |
| Mic-off collar | 300ms | Opacity to .4. |
| Error | None | Static tilt −6° at the base; static broken ring. |

No spring, no float, no spin, no confetti. The base stays planted in idle; the 2px state dip is the
only vertical movement besides the book's 1px. Press is the system token: 90ms down, 220ms release.
The large mascot scales to .97 on press.

## Turn sequence

`Play the turn` is a demo control, never autoplay. It walks the real order:

| Time | State | What the user sees |
|---|---|---|
| 0.0s | Listening | Eyes widen, book lowers, brick ring pulses. |
| 1.5s | Checking | Pupils up, flat mouth, dots orbit. |
| 2.9s | Grading | Eyes down, pencil appears (120), tick draws on the book. |
| 4.9s | Speaking | Jade three-arc ring, page mouth opens. |
| 7.3s | Idle | Status: "Turn complete. Senpai is idle. Tap to answer." |

A manual state choice or a tap on the mascot cancels the demo. In the product, the voice socket drives
the same order. No demo timing is a claim about server latency.

## Reduced motion

`prefers-reduced-motion: reduce` removes the breath, book rise, lens sweep, blink, listening ring
pulse, orbit, grading pencil/tick draw, page loop, state dip, and collar transition. Everything holds
its final state pose: the tick is drawn, the page mouth is open, the pencil is visible at 120, the
book is at its state height, the collar is dimmed in mic off, the eyes are open or closed as the state
says. The label and `role="status"` line still change. No state is carried by motion.

The blink timer also checks the media query and document visibility. If the setting changes while the
page is open, blinking stops and the eyes return open. The demo turn still steps through state
geometry because it is user-initiated content; the swaps are instant.

## Accessibility

- The mascot is a real `<button>`; the SVG is `aria-hidden`. The accessible name is
  "Senpai, [state]. [label]. Tap to show the next state." In production it is the one mic control.
- The 44px minimum is met by the 148–160px button, not just the drawing. State buttons are 44px; the
  demo action is 48px.
- `#status` is `role="status"` with `aria-live="polite"`. State changes write one short line; the SVG
  is not re-announced. Do not put `aria-busy` on an ancestor of the live region.
- Demo state buttons use `aria-pressed`; the group is labelled "Choose a state". They are prototype
  controls, not production UI.
- Focus: 3px ink outline on the mascot, 3px `rgba(182,74,53,.62)` on quiet buttons, ink on the gold
  action. Focus stays on the mascot when its state changes.
- The contact sheet's seven SVGs have `role="img"` and a short state description. The sheet is static
  so a screenshot, a low-power phone, and a reduced-motion reader see the same seven.
- 320px: the sheet drops to two columns, the last state spans the row, the controls wrap, and there is
  no horizontal scroll. At 200% text the labels wrap; the mascot does not resize.
- Colour is never the only signal: the ring, the closed eyes, the orbit, the tick, the dimmed collar,
  and the slash are shapes too. The gold pin is decorative. The glasses use 2px non-scaling rims so
  they survive at 72px; test on a dim screen.
- The base is a stamp shape, not a control. No keyboard focus lands on it.

## Mapping to the existing mic states

| Old mic state | New Senpai state | Copy change |
|---|---|---|
| Idle, surface orb, mic glyph | Idle | `Tap to answer` stays. |
| Listening, brick orb, 5-bar waveform | Listening | Same label; the brick ring and wide eyes carry it. No waveform on the body. |
| Checking, paper-deep orb, ellipsis | Checking | `Checking your answer…` stays; dots orbit the head. |
| — | Grading | New. `Marking what landed`; tick on the book. |
| Mic speaking, jade ring, speaker | Speaking | `Senpai is reading`. |
| Mic off, brick hairline ring | Mic off | Same label; collar dims; brick slash at the base; type-instead remains. |
| Error, brick ring, mic glyph | Error | Same label; tilt and broken ring. |

The mascot replaces the 72px orb and inherits its one-toggle contract: no stop square, no separate
stop button, no "tap to stop" that reads as a second action. The app-bar sound toggle is a different
control and never starts or stops recording. The companion and the reading voice are both Senpai; there is no separate voice name.

## Truthful tick and the base stamp

1. Checking means "I have your words, I am waiting for a result." No tick.
2. Grading means "I am comparing your words with the chapter." The pencil may appear; no tick yet.
3. The jade tick means at least one point landed. No tick for a failed grade or a missing result.
4. If the API has no grading event, do not render grading in production. Hold checking and move to
   speaking, or show the normal error line.

The base's brick face is a stamp mark, not a result and not a button. If the product uses a completion
stamp, it is a separate DOM element, not the mascot pressing itself. Do not make the base clickable.

## Implementation notes

- Single file, 388 lines. Inline SVG, CSS and JS. No libraries, external fonts, images, or network
  calls. System serif for the mascot label, system sans for controls.
- The SVG is generated from one state list, so the seven specimens and the large mascot cannot drift.
  All copy is static; no user input reaches `innerHTML`.
- The contact sheet disables animation. The large mascot is the moving specimen; seven simultaneous
  loops are noise. The sheet shows the end poses, including the glint, tick, page mouth, and dimmed
  collar.
- At 72px the pencil and stub hand are omitted. At 120px the hand holds the book; the grading pencil
  appears as a prop. The tick is present at both sizes.
- The `is-settling` class adds the 2px dip on state change and removes it after 240ms. The initial
  render does not dip.
- Verified in Chromium at 320, 390 and 1440; reduced motion emulated; no console errors; 0 horizontal
  overflow at 320; 7 sheet cells; 148px hero target; dip runs and clears; turn sequence completes.
- No `console.log`, no analytics, no Stitch markup.

## Open decisions

1. The glasses use r 7 at 72px (14px across), following §6.5. If the brief's "7–8px lenses" was meant
   as a diameter, the frames shrink and stop being the load-bearing teacher cue; test before changing.
2. The hair cap with two side locks can still read as a bob at 72px. Test with children and teachers;
   if it reads as a girl doll, shorten the locks and keep the collar flat. Do not add ribbons, a bun,
   or a topknot.
3. Does the API emit a grading event? The tick needs a truthful source. Until then, grading is a
   prototype state only.
4. Does the tick mean one point or the whole grade? A per-point result may need a row of ticks, or one
   tick for the first landed point.
5. The page mouth at 72px may read as a small tag or tongue. If so, simplify to an open ink line and
   let the jade voice ring carry speaking.
6. The base stamp is a shape, not a UI event. A completion stamp is a separate product decision.
7. A paper-on-ink focus-surface variant is later. The canonical is paper body on paper, with the 2px
   ink contour as the silhouette. Do not invert the face.
8. The character is kokeshi-inspired, not authentic. Do not add kimono, obi, geta, kanji, floral
   patterns, or a samurai cue; the collar, glasses, book, and seal are enough.
9. No gold forehead dot by default. If the character reads as too Japanese in testing, a quiet gold
   echo above the brows is an open question, not a default; consult Indian teachers and children first.
