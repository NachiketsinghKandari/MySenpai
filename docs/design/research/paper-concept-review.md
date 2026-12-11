# Paper concept review: the notebook reskin

Status: adversarial review, 10 Dec 2026. Branch `design/foundation`.
Scope: the proposed notebook/pen-and-paper reskin of the student surfaces — paper grain, page ruling,
a ruled recitation surface, a margin coverage rail, one 2px pen mark.
Not code, not a route change. No Stitch output. No screen was redesigned.

Authority for this review, in order: `stitch-global.md` (Marigold & Ink, and the sentence that it
supersedes "the Lamp & Leaf palette, the diya, and the Daily Leaf" — line 3), then
`.opencode/skills/interface-craft/SKILL.md` and `references/mysenpai.md` for the seven principles and
the authored exceptions. Where the two disagree on a number I name both and use the stricter one.

Method: the contrast figures below are computed, not estimated, with the WCAG 2.x relative-luminance
formula on the exact hexes in `stitch-global.md` §2.1. The legibility figures are computed from a
5.0-inch 854×480 panel (196 ppi) and the type sizes in `stitch-global.md` §2.3. The rendering
figures are computed from 390×844 at DPR 3. The arithmetic is reproduced in §7 so it can be checked
or overturned.

---

## 0. What is actually being proposed, and what already exists

Five elements, of which one is already in the repo:

| # | Element | Status |
|---|---|---|
| 1 | Soft grain behind every student screen | new |
| 2 | Faint horizontal ruling on the page (optional margin rule) | **already shipped in the prototype**, not in the app |
| 3 | Recitation surface as a notebook page: ruled answer area, ink word strip | new, and partly already specified |
| 4 | Coverage rail moved into the margin | new geometry for an existing component |
| 5 | One 2px "pen" mark | new, and unspecified |

Element 2 is live today in `app/public/design/design.css`:

- `:88` — `.app` background: `repeating-linear-gradient(0deg, rgba(23,37,31,0.018) 0 1px, transparent 1px 28px)` over `--paper`.
- `:604` — `.question-card` background: the same pattern at `rgba(23,37,31,0.03)`, 30px pitch, over a vertical gradient and `--paper-raised`.
- `:816` — `.celebrate-card`, same at `0.02`, 24px pitch.

A grep for `repeating-linear-gradient` in `app/src/` returns nothing. **The app ships no ruling at
all.** So this review is not judging an addition to a ruled product; it is judging a proposal to
promote a prototype texture into production and multiply it.

That reframing matters, because the prototype's ruling is only survivable at its current contrast
(1.037–1.056:1, §1) and its current contrast is below the threshold at which a line reads as a line.
The proposal asks for a *visible* notebook page. Those two facts cannot both hold.

---

## 1. Legibility

### 1.1 The measured contrast of the proposed rule

WCAG 2.x relative luminance, sRGB, no gamma shortcuts.

| Rule colour | Backdrop | Ratio | Under 1.2:1? |
|---|---|---|---|
| `#EFE5D2` (paper-deep) | `#F6EFDF` paper | **1.091:1** | yes |
| `#EFE5D2` | `#FFFDF7` surface | **1.228:1** | **no** |
| ink `#1C1B18` @ 3% | paper | 1.058:1 | yes |
| ink @ 6% | paper | 1.126:1 | yes |
| ink @ 8% | paper | 1.169:1 | yes |
| ink @ **9%** | paper | **1.194:1** | yes — the ceiling |
| ink @ 10% | paper | 1.217:1 | no |
| ink @ 9% | surface | 1.194:1 | yes |
| ink @ 10% | surface | 1.226:1 | no |
| `--line` (ink 14%) | paper | 1.329:1 | n/a — that is the hairline, a different job |
| `.app` as shipped, ink 1.8% | prototype paper `#f3ebdc` | 1.037:1 | yes |
| `.question-card` as shipped, ink 3% | `#fbf6ea` | 1.056:1 | yes |

Three findings fall out of one table.

**(a) The proposed value fails on the card, which is where cards are.** `#EFE5D2` is legal on the
page (1.091:1) and illegal on a surface card (1.228:1). Every student screen puts its text on
`--surface #FFFDF7` (`stitch-global.md` §2.8, `student-screens.md` §0 style block). A rule drawn
*behind the question* is by definition on the surface, so the proposal's own colour is out of spec at
the only place the proposal wants it.

**(b) The legal ceiling is ~9% ink, and at 9% it is not a rule.** 1.194:1 is 7.9% of the body text's
contrast (ink on paper is 15.03:1). A real exercise-book rule is not faint: a typical grey-blue
printed rule measures **2.0–2.6:1** (`#9AA0A6` on `#F6EFDF` = **2.30:1**; `#8C949C` = 2.68:1). To
reach 2.3:1 you need roughly **39% ink**, four times the legal ceiling. So the brief is internally
contradictory: a ruling that stays under 1.2:1 is a paper *tint*, and a tint does not read as a ruled
page at arm's length. You can have the metaphor or the cap, not both.

**(c) `paper-deep` is the wrong role.** `#EFE5D2` is already the fill for disabled controls, pressed
paper, skeletons, the offline band, and the drop area (`stitch-global.md` §2.1, §2.12; X-07; U1).
Using it as the rule means the loading skeleton sits at 1.091:1 *on top of* a rule at 1.091:1. On the
loading state the only content on screen becomes indistinguishable from the background pattern — the
skeleton reads as a thicker rule and the child sees a blank ruled page for up to 12 seconds
(`stitch-global.md` §2.12: "12s timeout then retry"). That is a state bug, not a taste note.

### 1.2 A 15px body at 1x on a 5-inch screen

Worst realistic target device: 854×480, 5.0-inch diagonal, 196 ppi, reporting `devicePixelRatio: 1`.
At DPR 1, one CSS pixel is one device pixel, so the physical size is:

| Size | Physical em | Print equivalent | x-height (0.53em) |
|---|---|---|---|
| 11px | 1.43 mm | 4.0 pt | 0.76 mm |
| 12px | 1.56 mm | 4.4 pt | 0.82 mm |
| **15px** | **1.95 mm** | **5.5 pt** | **1.03 mm** |
| 16px | 2.08 mm | 5.9 pt | 1.10 mm |
| 19px | 2.46 mm | 7.0 pt | 1.31 mm |
| 28px | 3.63 mm | 10.3 pt | 1.92 mm |

A Class 6 textbook sets body text at 11–12 pt. The contract's 16px body on this device is **5.9 pt**;
15px is **5.5 pt**. On the phone that is fine if it is held at 25–30 cm. In the classroom it is often
flat on a desk or shared between two children, which pushes the eye to 35–50 cm. At that distance a
1.03 mm x-height subtends **0.20° at 30 cm and 0.15° at 40 cm**. The psychophysical critical print
size for fluent reading is about **0.2° of x-height** (Legge & Bigelow); below it, reading speed
falls measurably even for adults with normal vision. A child in Class 3 is still decoding.

So: 15px at 1x on the target hardware is *already* at or under the floor for a desk-distance shared
device, before any texture is added. This is not the ruling's fault, but it is the context in which
the ruling has to survive, and it is why "faint" is not a free variable. Two consequences for the
proposal:

- The 6.7% extra x-height that 16px buys over 15px is the only headroom in the system. Spending
  visual contrast on a background pattern spends the same budget the glyphs need.
- Any decline to 12–13px helper text in the ruling's vicinity (`student-screens.md` uses 12px and
  13px labels heavily) lands at 0.82 mm x-height, **0.16° at 30 cm** — below the floor.

### 1.3 "Never touch text" is arithmetically hard, and impossible at 200%

The contract sets two different body line-heights and the proposal inherits the conflict:

- `mysenpai.md` §Type: Body **16px / 1.45** → a 23.2px line box.
- `stitch-global.md` §2.3: Body **16/26** → a 26px line box.

A typical sans has ascender + descender of about 1.2em, so a 16px glyph box is ~19.2px. That leaves
**4.0px** of clear leading at 16/1.45 and **6.8px** at 16/26. A 1px rule centred in 4.0px has 1.5px
clearance per side — sub-pixel after antialiasing at DPR 1, and it will visibly graze descenders on
the baseline above. At the contract's own line-height the safe gap barely exists.

At **200% text the ruling fails categorically.** Browser text zoom doubles the font and the line box
but not a `px` background gradient. At 32px/1.45 the line box is 46.4px; a 28px rule pitch puts
**1.66 rules inside every line of text**; a 30px pitch puts 1.55. "A rule never touches text" cannot
hold at 200% with a px pitch. If you make the pitch `em`-based it scales to 56–60px and stays clear —
but then the 1px stroke becomes **2px**, which is the 2px pen mark you were trying to author
separately, and it now sits inside a line language that only allows 1px (`stitch-global.md` §2.6:
"Every other separation is a 1px `line` hairline or 24px of space").

Either branch loses. This alone is enough to put the ruling inside cards out of court.

### 1.4 The squint test resolves it

`SKILL.md` §After you code, test 1: "Squint: can you still see the hierarchy?" Squinting is a
low-pass filter. A 1px line at 1.19:1 blurs into the paper; a 30px-pitch grating is *exactly* the
spatial frequency the eye suppresses first. The ruling disappears under the squint test, which is a
direct proof that it is doing no hierarchy work. By `SKILL.md` principle 2 — "Information before
decoration. If an element carries no information, it is not there" — it is not there.

---

## 2. Cognitive load

### 2.1 The line count

A ruled page at 28px pitch on an 844px viewport draws **30 rules**; at 30px, **28**; at 320×568,
**20**. The current student screens carry roughly 4–8 real hairlines (card border, row dividers,
app-bar edge). The ruling multiplies visible horizontal edges by about **5×**, and every one of them
is a horizontal edge competing with the card border it runs behind.

The numbered coverage rail (`stitch-global.md` §2.14) is six circles and one label. On L2 that means
**28 background lines for 6 nodes — 4.7 decorative rules per unit of actual information.**

The contract's own gate is `SKILL.md` §Before you code step 3: "Sketch the hierarchy in plain text,
top to bottom. More than five blocks means cut." A full-screen texture is a sixth block that does not
appear in the hierarchy at all — which is the tell that it is not structure.

### 2.2 Four horizontal line languages on one card

This is the load problem that matters, and it is specific to L3. The partial-feedback screen already
spends horizontal line weight on *meaning* (`student-screens.md` L3):

| Line | Weight | Meaning |
|---|---|---|
| solid jade underline | 1px | words the child said |
| dashed muted underline | 1px | words still remaining |
| jade underline | **2px** | the next two to four words to say |
| background ruling | 1px | nothing |

Add a ruled page and the child is asked to ignore one horizontal line style in order to read three
others, on the one screen where the whole feedback model *is* the line style. `student-screens.md`
L3 states the stakes: "No red. No cross. No score." The strip is the only thing telling a stuck child
what to do next. Putting a decorative grating directly behind it is the single worst placement in the
product, and the proposal puts it there ("ruled answer area, ink word strip").

### 2.3 The "ink word strip" is not a reskin, it is a regression

L3 already specifies the component: "the expected answer as a sentence strip, 19px serif, line height
1.55 … the spoken prefix in jade … the remaining words in muted, dashed … the next two to four words
in ink with a 2px jade underline" (`student-screens.md` L3). If "ink word strip" means restyling that
strip to look like ink on paper, it erases the jade/dashed/2px-jade encoding that carries the feedback.
If it means adding a *second* strip, it duplicates a component the contract says must appear once.

Either way, the correct answer is: **the L3 strip is unchanged.** It is already the closest thing in
the product to a pen on paper, and it earns the metaphor by carrying information.

### 2.4 Where the ruling must stop

Non-negotiable, in priority order:

1. **Behind any card or sheet.** Cards are `--surface` (`stitch-global.md` §2.8). This is the only
   place a rule can touch a glyph (§1.3).
2. **Behind the L3 sentence strip.** The line *is* the content (§2.2).
3. **Behind the numbered coverage rail and its label.** §2.14 makes the rail the chapter's only map;
   a second grid behind it is exactly the "second grid" the brief asks about, and the rail loses.
4. **Behind the prompt.** The prompt is 28/34 (`stitch-global.md` §2.3) and runs 1.03 line-height in
   the prototype (`.card-prompt`, `design.css:646`). A 30px pitch through 34px type cuts every line.
5. **Inside the L5 textarea.** A ruled input desyncs the moment text wraps and again at 200% (§1.3),
   and L5 is explicitly the fallback path — decorating it adds weight to the route we do not want to
   encourage.
6. **Behind the mic dock.** The dock sits on paper (`student-screens.md` L2 step 5). A rule through a
   72px orb ring is noise at the exact point of action.
7. **In loading, error, and offline states.** Skeletons are paper-deep blocks in the real layout, no
   shimmer (§2.12; X-08). A paper-deep rule plus a paper-deep skeleton is one grey field (§1.1c).
8. **In the D1 sheet and the L7 completion card.** L7 is a held card whose whole design is restraint;
   D1 is a modal where the quoted context block is the only "paper" allowed.

Which leaves: the page background, outside every card. See §6.

---

## 3. Rendering risk

### 3.1 feTurbulence: cost and memory

A full-viewport grain layer at 390×844 on DPR 3 rasterizes to **1170 × 2532 = 2.96 Mpx**, which is
**11.3 MB per RGBA buffer**. A filter needs at least the source and the filtered result, so budget
**22–24 MB** for one background texture, plus the composited layer. On a 1 GB device the browser's
tab budget is roughly 64–128 MB; the grain is **17–35% of it** before a single card is drawn.

Cost side: `feTurbulence` with `numOctaves="3"` is a per-pixel fractal-noise evaluation — three
octaves across channels — and in practice it is a software raster path for large filter regions,
which is the case here. It also disables partial rasterization: the whole 2.96 Mpx element is
rasterized even when 10% is on screen. And it is re-run on every raster invalidation — orientation
change, viewport resize, zoom, font load, theme change. Order of magnitude on a 2014-class
Cortex-A53: **tens to low hundreds of milliseconds** per raster. That is a visible blank or a jank
frame on first paint, on the device where first paint is already slow.

`mix-blend-mode: multiply`, the usual companion to a grain layer, forces a separate composited layer
and takes the element off the fast scroll path. On Android this is a known jank source, not a
theoretical one.

### 3.2 The grain is invisible on the target hardware and visible only on the designer's

This is the decisive finding.

- **Most budget 480p panels are 6-bit + FRC** (262,144 colours). The quantisation step is **4.05
  levels per channel**. A grain at the opacity that looks right (0.02–0.04 on paper) has a typical
  deviation of **2–3 levels**. That is *below one panel step*. The panel cannot show it: it either
  averages it away through FRC temporal dithering (which turns the grain into a 60 Hz flicker field
  that beats against scroll) or drops it entirely.
- **8-bit OLED** is the opposite failure. A 2–3 level deviation is 0.8–1.2% luminance. At low
  brightness that is inside the band where 8-bit dithering becomes visible as patchy mura; below it
  the noise quantises into flat bands. The usable window is narrow and device-dependent.
- **DPR is not invariant.** `baseFrequency="0.8"` is a 1.25 CSS px period. At DPR 1 that is 1.25
  device px; at DPR 3 it is 3.75. The *same CSS produces visibly different grain sizes* on a DPR 1
  phone and a DPR 3 phone. Grain is a physical-pixel texture; CSS cannot author one.
- **Moiré at fractional DPR.** DPR 1.5 is common on 480p Androids. A 1.25px period sampled at 1.5×
  alternates 2px and 1px rows, producing a 3px beat. That is a regular pattern, not noise — which is
  precisely the moiré failure mode.

Net: the effect is unverifiable on the devices the product targets, and it will look acceptable on
the reviewer's phone. That is the worst possible property for a texture.

### 3.3 The 28/30 pitch beat is already in the code

`design.css:88` draws 28px rules on `.app`; `design.css:604` draws 30px rules on `.question-card`,
which sits on top. Two gratings at 28 and 30px interfere at **420px** (`28×30 / 2`). During the
`swipe` transition (420ms, `stitch-global.md` §2.11) the card translates 118% — about 996px — so the
child sees **~2.4 broad bands drift down the card** at the exact moment of the swipe. At today's
1.05:1 nobody notices. Raise the ruling to the 1.15–1.2:1 the proposal needs and it becomes a visible
flutter on every card change. If a ruling ships at all, **one pitch for the whole tree**, or it is a
motion artefact waiting for contrast.

### 3.4 PDF, export, screenshot

- **Print / `window.print()`.** Chrome re-rasterizes SVG filters at print DPI; 390×844 CSS at 300 dpi
  is ~1220×2640 = 3.2 Mpx, which is another full filter pass at the slowest possible moment. Filters
  on fixed/background layers are also a known drop-out case in paginated output — the texture would
  be present on screen and absent on paper, so the concept has two different faces.
- **Screenshots.** `AGENTS.md` §Definition of done requires captures at 390 and 1440. A DPR-dependent
  grain means the 390@DPR2 and 1440@DPR1 captures show different textures. Reviewers comparing them
  see a difference that is not a design decision. A ruling gradient, by contrast, is DPR-stable and
  captures cleanly.
- **The audit cannot see it.** `scripts/audit-ui.mjs` counts emoji, `Sparkles`, raw hex, gradient
  declarations, and pill radii. An SVG filter is invisible to all five checks. A grain layer would be
  the only atmospheric effect in the product that the machine check cannot audit — and `mysenpai.md`
  §Shape and material already says "two very low-opacity repeating rules, **not a background image**".

### 3.5 The cheapest safe recipe

**No grain.** It fails on the target panel (§3.2), costs a quarter of the tab's GPU memory (§3.1),
evades the audit (§3.4), and is banned by `mysenpai.md:166` and `stitch-global.md` §2.6.

If grain is declared non-negotiable, the only defensible build is:

- one **128×128 neutral-alpha PNG/WebP tile**, ≤4 KB, `background-repeat: repeat`,
  `background-size: 128px 128px`;
- ink-neutral, alpha **0.02–0.03**, no `mix-blend-mode`, no filter, no `position: fixed` layer;
- cost: one decode (~0.1ms) plus one tiled draw (~0.1–0.3ms) on the GPU, ~0 bytes retained.

That is cheap and stable. It is still a texture image, so it still violates the contract, and it is
still DPR-dependent in apparent grain size. Cheap and stable is not the same as allowed.

---

## 4. Contract fit

Quoted verbatim, with the section that owns each rule.

### 4.1 What is allowed

| Rule | Where | Effect on the proposal |
|---|---|---|
| "Paper ruling + body vignette — It is the material of the notebook" | `mysenpai.md` §Authored exceptions (line 96) | **A ruling is permitted.** The concept is not banned at the door. |
| "No gradient fills. Textures are limited to the paper ruling, the body vignette, the diya glow, and the completion flash." | `mysenpai.md` §Color rules (line 137) | Ruling = allowed. Grain = a fifth texture = **not** allowed. |
| "The paper ruling, the body vignette, the single diya glow, and the completion flash are the only allowed atmospheric effects." | `SKILL.md` hard ban 3 (lines 51–53) | Same reading. The list is closed. |
| "Paper texture: two very low-opacity repeating rules, **not a background image**." | `mysenpai.md` §Shape and material (line 166) | Caps the ruling at **two** and forbids the image path. |

Note the tension the exception table already carries: `mysenpai.md` predates `stitch-global.md`,
whose line 3 says it "supersedes the Lamp & Leaf palette, the diya, and the Daily Leaf" but not the
paper. The paper exception survives. The diya does not.

### 4.2 What must be cut, with the rule it breaks

| Proposed element | Violates |
|---|---|
| **Grain / feTurbulence** | `stitch-global.md` §2.6: "No inner shadows, no glow, no bevel, no glass, **no texture image**." §3 global prompt: "No gradients, no glass, no blur, no glow, no decorative blobs or doodles, no 3D, **no texture**." `mysenpai.md:166`: "not a background image." `mysenpai.md:137`: the texture list is exhaustive. `SKILL.md` hard ban 3: the atmospheric list is exhaustive. **Four separate bans.** |
| **`#EFE5D2` as the rule on a card** | The brief's own 1.2:1 cap — measured **1.228:1** on `#FFFDF7`. Also collides with `--paper-deep`'s other jobs (skeleton, disabled, offline, drop area) per §2.1 and §2.12. |
| **Ruled answer area inside the card** | `mysenpai.md` §Recitation deck: the card anatomy is label / prompt / cue / answer zone / bottom line. Adding a write-in surface is a new component, and a false affordance in a voice product (§5.4). |
| **"Ink word strip"** | `student-screens.md` L3 already owns the sentence strip and its jade / dashed / 2px-jade encoding. Restyling it to "ink" deletes the feedback. |
| **Coverage rail in the margin** | `stitch-global.md` §2.14 fixes the rail as numbered circles with "Rail label, one line under the rail", at 24px on the card, 28 completion, 32 report. `student-screens.md` L2 places six 24px circles under the app bar, and the 320px state shrinks them to 20px. A vertical margin rail is a new component, a new size, and a new geometry. |
| **The margin rule itself** | Not a banned object, but it costs the measure: at 320px, `320 − 20 − 32 − 20 = 248px` of card, minus 2×20 padding = **208px of text ≈ 26 characters per line** at 16px. At 390 it is 35. The comfortable band is 45–75. Every paragraph gains ~2 lines on the one screen that must not scroll (`mysenpai.md` §Recitation deck: "The recitation deck does not scroll"). |
| **The 2px pen mark** | `stitch-global.md` §2.6: "Every other separation is a 1px `line` hairline or 24px of space." `mysenpai.md:163`: "Border: 1px ink at `--line`." And 2px is already spoken for — it is the L3 "next words" underline. A decorative 2px mark makes the semantic 2px ambiguous. |
| **Any second gold or second action introduced to "sell" the notebook** | `stitch-global.md` §2.2: "One gold button per view." Not currently proposed; named here because a ruled page invites a "Write it instead" button, which would be the second primary on L2. |

### 4.3 The audit arithmetic

Running `node .opencode/skills/interface-craft/scripts/audit-ui.mjs --all` on this branch reports:

```
gradients: 13 (allowed: paper ruling, vignette, diya glow, completion flash)
```

The allowance is **4** for the whole tree; the tree is already at **13**. A ruling implemented as
`repeating-linear-gradient` is counted as a gradient, one declaration per selector. Ruling six
student screens adds six. Ruling cards adds more. The mechanism is right (a gradient, not an image),
but the budget is already blown by 3×, so the proposal would make the one quantitative texture check
worse while the one qualitative texture check (grain) stays invisible to it.

---

## 5. Product risk

### 5.1 The red pen

`mysenpai.md` §The direction names the reference world explicitly: "paper, ink, **a teacher's red
pen**, a report card, a chapter page" (line 36). The notebook metaphor does not import the pen by
accident — the pen is already in the brief. The question is whether it belongs on the child's
rehearsal surface.

It does not. `student-screens.md` L3 forbids it twice: "No red. No cross. No score." and "No red, no
cross, no score, no idea chips, no key-point chips." The recitation deck's promise is "A half answer
is still a start" (`mysenpai.md` §Copy voice rules) and "No marks. No timer." (`mysenpai.md` §What
stays). A literal exercise book is the one artefact in Indian schooling that *always* comes back
marked. The more convincing the paper, the more the child expects the correction — and the absence of
a mark stops reading as reassurance and starts reading as "not marked yet".

The concrete collision is on L2: while listening, the mic orb is "filled brick `#B3402E` with a stop
glyph" (`student-screens.md` L2, steps 5 and the 320px state). On a ruled notebook page, **a red disc
sitting on the answer area while the child speaks** reads as the teacher's mark on the work in
progress. That is not a hypothetical: brick is defined as "errors, recording, pending"
(`stitch-global.md` §2.1), i.e. the colour already conflates recording and error, and the notebook
frame is what tips it to "error".

### 5.2 The margin is where the mark goes

`stitch-global.md` §2.14 makes the coverage rail the chapter's map. The proposal moves it to the
margin. In an Indian exercise book, the margin is where the teacher writes the score and the date.
Putting *progress* in the margin puts it in the exact position of a mark, in a product that spent
`streak-leaderboard-design.md` §5.3 removing every position, zero, rank, and bottom-of-class. The
metaphor re-imports the scoreboard the product deleted.

This is also a restraint collision: `streak-leaderboard-design.md` §3.1 fixes P1 at "Four blocks, one
gold, no charts, no rings, no badge grid." A ruled page with a margin rail is a fifth block and a
badge grid in everything but name.

### 5.3 One page cannot span Class 1 to Class 10

The product serves grades 1–10 on the same surfaces. Four-line ruling, a margin, and a pen mark are
the grammar of a primary-school handwriting book. A Class 9 child reciting "The Road Not Taken"
(`student-screens.md` sample data) on a ruled page is being handed a Class 3 artefact. The current
metaphor is a *material* one — paper on a warm desk — and it scales because it makes no claim about
the writer's age. A literal page makes one, and it is the wrong one for half the audience.

Test it directly: `SKILL.md` §After you code, test 3 ("Swap-logo") passes either way, but add the
age question — "would a 15-year-old accept this surface?" The ruled page fails it.

### 5.4 A false affordance in a voice product

Every rule on a notebook page is an invitation to write. The child cannot write: the loop is
speak → grade → read back, and L5 is a *fallback* textarea, not a page. A ruled "answer area" is the
single strongest writing affordance you can draw, offered on a screen whose only legitimate input is
a microphone. The predictable failure is a child tapping the ruled area expecting to write, and the
mic dock — the actual control — losing the competition for the first touch.

A false affordance is also a contract failure in its own right: `SKILL.md` principle 1, "One primary
action. If two things compete for the first click, one is wrong."

### 5.5 Shared device

A notebook is a personal object with a name in the corner on the first day of term. The brief states
the context: shared low-end Android devices, often in a classroom. An empty margin on a shared phone
reads as a missing name — someone else's book, or a book not yet claimed. That is a small, constant
note of exclusion on the one screen that is supposed to be the child's own.

---

## 6. Verdict

**Adopt a quieter version — and the quiet version is smaller than what already exists.**

Four of the five elements are cut. The one survivor is the page-level ruling, at a contrast where it
is a paper stock rather than a ruled page. Stated plainly: **inside this contract you can have paper
texture, or you can have a notebook, and the notebook is the thing that does not fit.**

Be honest about that in the design review. A ruling at 1.037:1 in the 20px gutters between cards does
not read as a notebook; it reads as slightly warmer paper. If the team wants the *notebook*, the
contract has to move first — the 1.2:1 cap, the one-texture-per-surface rule, and the 1px line
language all have to be renegotiated together, and that is a different document than this one.

### 6.1 The smallest viable version

Four lines of spec. Nothing else ships.

1. **Page background only.** `repeating-linear-gradient(0deg, rgba(28,27,24,0.018) 0 1px, transparent 1px 28px)` over `--paper #F6EFDF`. Measured **1.037:1**. Ink alpha, not `paper-deep` (see §1.1c).
2. **One pitch for the whole tree: 28px.** Never 30px. The 28/30 beat (§3.3) is a motion artefact.
3. **Scope: the page root only.** Not behind a card, sheet, textarea, rail, dock, skeleton, or the
   L3 strip. The rule is visible in the 20px gutters and the 12–24px section gaps, and nowhere a
   glyph lives. If a screen has no gutter, it has no ruling, and that is correct.
4. **`forced-colors: active` removes it.** Acceptable, because it carries no information.

Cost: zero new images, zero filters, zero new colours, zero new radii, one gradient declaration on
the page root instead of one per screen.

### 6.2 The cut list, explicitly

| Cut | Why |
|---|---|
| **Grain, in any implementation** | Invisible on 6-bit target panels (§3.2); 22–24 MB per screen (§3.1); banned four times (§4.2); invisible to the audit. **No grain.** |
| **Ruling inside cards, sheets, and the deck** | It cannot clear the text at 16/1.45 (§1.3) and it fails at 200% text (§1.3). |
| **The margin rule** | Costs 26 characters per line at 320px on a screen that must not scroll (§4.2). |
| **The coverage rail moved to the margin** | §2.14 geometry; and the margin is where the mark goes (§5.2). |
| **The ruled answer area** | False affordance in a voice product (§5.4). |
| **The "ink word strip"** | L3's strip is already correct and carries the feedback (§2.3). |
| **The 2px pen mark** | Breaks the 1px line language and steals the semantic 2px from L3 (§4.2). |
| **Any texture on L7, P1, E1** | L7 is a held card; P1 is "four blocks, one gold" (`streak-leaderboard-design.md` §3.1); E1 is evidence. None of them is a place to add material. |

### 6.3 What to keep from the concept

Not nothing. The proposal is right about one thing that the current build has already lost: **the
recitation card should feel like the page you are working on, not a modal floating over one.** The
cheapest way to get that is not texture — it is the existing surface hierarchy. `design.css:604`
already stacks a 30px card rule over a vertical gradient over `--paper-raised`, which is why the
prototype's card reads as a sheet. If that feel is wanted in the app, the honest move is to raise
the card's *elevation and edge* (`--shadow-card`, a 1px `--line` border) and drop the gradient
behind it, not to add a third texture.

That is a one-line change to a shadow token. It is also the version a child will never notice, which
is the point.

---

## 7. Arithmetic, so it can be checked

```text
contrast(a, b) = (max(L) + 0.05) / (min(L) + 0.05)
L = 0.2126 R + 0.7152 G + 0.0722 B,  C_lin = ((C_srgb + 0.055) / 1.055) ^ 2.4

paper   #F6EFDF  L = 0.8665
surface #FFFDF7  L = 0.9823
deep    #EFE5D2  L = 0.7904
ink     #1C1B18  L = 0.0110

deep / paper   = 1.091     deep / surface = 1.228
ink 9%  / paper = 1.194    ink 9%  / surface = 1.194
ink 10% / paper = 1.217    ink 10% / surface = 1.226
#9AA0A6 / paper = 2.30     (a real exercise-book rule)

physical size: 5.0in, 854x480 -> 196 ppi;  1 CSS px at DPR 1 = 1/196 in
  15 px = 1.945 mm = 5.51 pt;  x-height (0.53em) = 1.031 mm
  16 px = 2.075 mm = 5.88 pt;  x-height = 1.100 mm
visual angle of 1.031 mm at 30 cm = 0.197 deg; at 40 cm = 0.148 deg
critical print size ~0.20 deg of x-height

grain raster: 390*3 x 844*3 = 1170 x 2532 = 2.96 Mpx; RGBA = 11.3 MB per buffer
6-bit panel step = 255/63 = 4.05 levels
28/30 pitch beat = 28*30/2 = 420 px
320 px margin rail leaves 208 px of text = ~26 characters at 16 px
```

---

## 8. One-line answer for the design review

> Keep the paper; cut the notebook. The ruling is allowed at 1.04:1 in the gutters, grain is banned
> four ways and invisible on the target panels, the margin rail puts progress where the teacher writes
> the mark, and a ruled answer area invites a child to write on a voice product. The smallest
> surviving version is one 28px ink-alpha rule on the page root and nothing else.
