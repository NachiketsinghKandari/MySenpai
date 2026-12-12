# Paper surface

> **Decision, 10 Dec 2026: the faint rule only.** Every Stitch screen ships one
> 1px rule at `rgba(28,27,24,.02)` on a 28px pitch, no grain, no margin rule, no
> clear masks. The 1.18:1 study below is kept as the reason not to go stronger:
> at that contrast the rule cut through labels and needed per-block clears. One
> value, everywhere.

> **Research record, not the build recipe.** The decision box above is the rule. The grain,
> margin rule, clear masks, and 0.085 value in the body are the rejected study.

Notebook stock for the app background: warm paper, a soft grain, a 1px ruling, and an optional
margin rule. Study date 10 Dec 2026. Prototype: `app/public/design/paper-surface.html` (self-contained,
no network requests, no motion).

**Default: b, grain + ruling.** It is the only density that reads as a notebook at 390 without
putting a line through a word. (a) is the fallback for a fixed, card-filled screen; (c) is a
wide-sheet addition, not a mobile default.

## What it is, and what it is not

- It is the page's paper, not a panel. The stock is `--paper` plus one inline grain tile; the ruling
  is a separate layer behind the content.
- It is not a baseline grid. The 28px rule does not try to align with 16px/1.45 body text; it is
  cleared under prose, so the mismatch is never seen.
- It is one derived colour, not a new hue. The rule is ink at 8.5% alpha over paper. The grain is a
  greyscale SVG blended into the paper; it has no colour of its own.
- It is not an image asset. The grain is a 622-byte URL-encoded SVG data URI; the ruling is a CSS
  gradient. Nothing is requested from the network.
- The only gradients in the system are the ruling's 1px stop pattern and the mask that feathers the
  paper field under text. Both belong to the authored "paper ruling" exception. There are no
  gradient fills.

## Tokens used

| Role | Value | Use in the study |
| --- | --- | --- |
| paper | `#F6EFDF` | the stock |
| paper-deep | `#EFE5D2` | the lab desk around the samples |
| surface | `#FFFDF7` | cards, sheets, inputs |
| ink | `#1C1B18` | body text, rule base, borders |
| ink-soft | `#3E3A33` | secondary body |
| muted | `#5E5A50` | meta, captions |
| jade | `#2F6B4F` | progress, completed rail nodes, chips |
| gold | `#F2B134` | the one primary fill |
| gold-deep | `#7A4E00` | the 3px button ledge, link underline |
| stamp | `#B3402E` | stamped labels |
| line | `rgba(28,27,24,.14)` | 1px card border |
| rule (derived) | `rgba(28,27,24,.085)` | the ruling and margin, nothing else |

No new hue. The rule is the same ink as the text; only its alpha differs.

## Measured contrast

WCAG 2.x relative luminance, sRGB. Rendered values were read from a Chrome headless screenshot at
DPR 1 (row medians across a clean 270px strip of the 390px sample), not from design intent.

| Pair | Ratio | Notes |
| --- | --- | --- |
| rule / paper, nominal | **1.183 : 1** | `#E3DDCE` on `#F6EFDF` |
| rule / paper, sampled | **1.179–1.191 : 1** | the 1px row varies with the grain under it; all ≤ 1.2 |
| ink / paper | **15.03 : 1** | the current flat-paper ratio |
| ink / grain, mean | **15.03 : 1** | grain mean is exactly `(246,239,223)` |
| ink-soft / paper | 9.87 : 1 | secondary body |
| muted / paper | 6.00 : 1 | legal at 12–14px |
| ink / surface | 16.93 : 1 | card text |
| jade / paper | 5.49 : 1 | progress text |
| stamp / paper | 4.97 : 1 | stamped labels |
| ink / gold | 9.11 : 1 | primary button label |

**Line calculation.** 8.5% of `#1C1B18` over `#F6EFDF` is
`(246×.915 + 28×.085, 239×.915 + 27×.085, 223×.915 + 24×.085) = #E3DDCE`. Relative luminance
0.7250 against paper's 0.8666 gives `(0.8666 + .05) / (0.7250 + .05) = 1.183:1`. The target is
≤ 1.2:1.

**Body text on the textured stock.** The grain is luminance-neutral by construction: its mean is
exactly the paper token `(246,239,223)`, so the mean body ratio is **15.03:1, unchanged** from flat
paper. The grain's per-channel standard deviation is 4.1 levels (1x), so a single background pixel
sits between about 14.7:1 and 15.4:1 at ±1σ; the text field's measured mean governs legibility and
never approaches the 4.5:1 floor. Ink-soft on the same stock remains 9.87:1.

## Sizes

| Part | Value | Why |
| --- | --- | --- |
| grain tile | 140 × 140 CSS px | one tile; features ~1.25px at 1x, vector at DPR 2 |
| grain bytes | 564 B decoded, 622 B URL-encoded, 657 B with `url("")` | under 2 KB |
| ruling pitch | 28px | ~7mm exercise-book rule; a step on the 4px spacing scale |
| ruling thickness | 1px | 2 device px at DPR 2; the alpha keeps it light |
| first rule | 18px from the sheet top | a page header margin, not a line on the edge |
| vertical clear | 8px beyond the text box | no rule can enter the line box |
| horizontal clear | 10px beyond the text box (6px at ≤340px) | gutter-safe at 320 |
| margin, phone | 8px from the sheet edge | 12px left of the 20px content edge; binder rule |
| margin, desktop | 368px from the sheet edge | 32px left of the 640 column at x=400 |
| card | surface fill, 1px `line`, 20px radius, `--shadow-card` | the product card |

## The recipe

### 1. Grain

Decoded SVG (the CSS holds it URL-encoded in a custom property):

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="140" height="140">
  <filter id="n" color-interpolation-filters="sRGB">
    <feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="4" stitchTiles="stitch"/>
    <feColorMatrix type="saturate" values="0"/>
    <feComponentTransfer>
      <feFuncR type="linear" slope="2.6"  intercept="-.8"/>
      <feFuncG type="linear" slope="1.46" intercept="-.23"/>
      <feFuncB type="linear" slope=".73"  intercept=".135"/>
      <feFuncA type="linear" slope="0"    intercept="1"/>
    </feComponentTransfer>
  </filter>
  <rect width="100%" height="100%" filter="url(#n)"/>
</svg>
```

The filter must interpolate in **sRGB**, not the SVG default linearRGB. In linearRGB the noise mean
lands around 0.73 sRGB and lifts the stock by up to 14 levels in blue. With sRGB, the mean is 0.5.

The per-channel slopes equalise the overlay's luminance deviation. `background-blend-mode: overlay`
has a slope of `2 × (1 − Cb)` per channel; on this paper that is 0.071 (R), 0.126 (G), 0.251 (B).
Scaling the inverse ratios to 0.73 gives 2.6 / 1.46 / 0.73, so each channel moves by the same ±4.1
levels and the grain stays warm, never blue-speckled.

```css
:root {
  --paper: #F6EFDF;
  --ink: #1C1B18;
  --grain: url("data:image/svg+xml,..."); /* the encoded SVG above */
  --rule: rgba(28, 27, 24, 0.085);
  --rule-step: 28px;
  --clear-x: 10px;
  --clear-y: 8px;
  --margin-x: 8px;
}

.sheet {
  position: relative;
  background-color: var(--paper);
  background-image: var(--grain);
  background-size: 140px 140px;
  background-blend-mode: overlay;
}
```

### 2. Ruling

```css
.ruling {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background-image: repeating-linear-gradient(
    to bottom,
    var(--rule) 0 1px,
    transparent 1px var(--rule-step)
  );
  background-position: 0 18px;
}

.has-margin .ruling::after {
  content: "";
  position: absolute;
  top: 0; bottom: 0; left: var(--margin-x);
  width: 1px;
  background: var(--rule);
}

.page { position: relative; z-index: 1; }
```

The ruling layer is above the grained paper and below the content. Because the rule is 8.5% alpha,
the grain under it reads through the line. The margin is the same alpha; it is never stronger than
the ruling.

### 3. Clear: the mask under reading text

Every direct-on-paper text block is wrapped in `.clear`. The pseudo-element is a piece of the same
stock, inset 8px top/bottom and 10px left/right, with a two-axis feathered mask:

```css
.clear { position: relative; isolation: isolate; }

.clear::before {
  content: "";
  position: absolute;
  inset: calc(-1 * var(--clear-y)) calc(-1 * var(--clear-x));
  z-index: -1;
  background-color: var(--paper);
  background-image: var(--grain);
  background-size: 140px 140px;
  background-blend-mode: overlay;
  -webkit-mask-image:
    linear-gradient(90deg, transparent 0, black var(--clear-x),
                    black calc(100% - var(--clear-x)), transparent 100%),
    linear-gradient(180deg, transparent 0, black var(--clear-y),
                    black calc(100% - var(--clear-y)), transparent 100%);
  -webkit-mask-composite: source-in;
  mask-image:
    linear-gradient(90deg, transparent 0, black var(--clear-x),
                    black calc(100% - var(--clear-x)), transparent 100%),
    linear-gradient(180deg, transparent 0, black var(--clear-y),
                    black calc(100% - var(--clear-y)), transparent 100%);
  mask-composite: intersect;
}
```

The fill is paper plus the same grain, so the only thing that disappears is the rule; the stock
continues. The grain's phase differs from the sheet's tile, but the statistics are identical and the
grain is stochastic, so there is no seam to see. The mask is the only gradient in the clear, and it
is a mask, not a fill.

- **Cards** are opaque `--surface` with a 1px `line`; the ruling is occluded naturally, so no mask
  is needed inside a card.
- **The margin** sits outside the column (8px on a phone, 368px on the desktop), so it never needs a
  clear. It is visible for the full height, including beside cards.
- **Fallback:** without `mask-composite`, the clear is a hard-edged paper rectangle. The ruling
  still never crosses a glyph; only the feather is lost.

Why per-block rather than one column mask: on a 390 screen the reading column is almost the whole
sheet. A column mask would erase every rule and leave a blank page; per-block clears keep the ruled
gutters and the gaps between blocks, and they work at both 390 and 1440 with the same code.

## The behind-text test

`paper-surface.html` shows one 16px/1.5 paragraph directly on the stock, with the ruling on. The
paragraph is wrapped in `.clear`: the nearest rule stops 8px above the line box and 10px to the side,
and no rule enters the text. The measured text ratio is 15.03:1 (mean), the same as flat paper. The
grain remains visible through and around the clear, so the text is on stock, not on a flat patch.

## 320 / 390 / 1440

| Viewport | Behaviour |
| --- | --- |
| 320×700 | The phone specimen is 284px (the lab's 18px gutters); the page gutter is 16px, the clear feather 6px. The card label wraps `Due today` to a second line intact; the six-node rail is 206px inside a 212px card; no horizontal overflow. |
| 390×844 | The phone specimen is 354px in the lab (authored at 390; the lab's 18px gutters shave it); the page gutter is 20px, the clear 10px. The 700px sheet leaves ~190px of ruled tail, enough to read the density. No overflow. |
| 1440×900 | The three specimens are 390px each, side by side (1210px plus 20px gaps), at 1:1. The desktop sample is authored at 1440×900 inside a 1376px lab column, so it is shown at 95.4%; its layout coordinates are 1:1. No overflow. The margin is 368px, 32px outside the 640 column. |

The 1440 sample is a **specimen**, not a responsive desktop implementation: it is authored at 1440
and scaled to the column (0.954 at 1440, 0.244 at 390, 0.196 at 320). The 390 frames above it are
the readable 1:1 surface. The app itself uses the same column at its own breakpoint, not a transform.

## Performance

- **Bytes:** grain 564 B decoded / 622 B encoded / 657 B as the CSS `url(...)`; ruling 0 B (gradient);
  clear 0 extra bytes (reuses the same custom property). No image, font, or script request.
- **Requests:** 0. Verified with `performance.getEntriesByType('resource')` at 320, 390, and 1440.
- **Paint:** one 140px tile, one full-screen gradient, and 3–5 small masked paper fields per screen
  (the study page has 15 because it shows five specimen surfaces). `background-blend-mode` is
  paint-time and cached; there is no runtime SVG filter. No `backdrop-filter`, no `mix-blend-mode`
  above content, no per-frame work.
- **Motion:** none. No `animation` or `transition` is declared, so `prefers-reduced-motion` has
  nothing to stop. The only script is the small desktop scale on resize (no timer, no scroll
  listener).
- **Layout stability:** the sheet and ruling are absolute/background layers; they do not affect
  layout. Cards and text keep their sizes, so the stock adds no CLS.

## Verification log

Chrome headless, 10 Dec 2026, DPR 1 and a DPR 2 spot check at 390:

- 320×700: `scrollWidth 320 = clientWidth 320`; 0 console errors; 0 resources.
- 390×844: `scrollWidth 390 = clientWidth 390`; 0 console errors; 0 resources.
- 1440×900: `scrollWidth 1440 = clientWidth 1440`; 0 console errors; 0 resources.
- Rendered paper median `(246,239,223)` = the paper token. Grain per-channel σ 4.1 levels at 1x.
- Rendered rule rows at 28px pitch: `#E3DCCE` (1.191:1) and `#E4DDCF` (1.179:1); nominal
  `#E3DDCE` (1.183:1). All ≤ 1.2:1.
- No rule crosses the 16px paragraph in the behind-text sample; the rule stops at the clear's
  feather.

## Recommendation

**Ship b.** The grain alone is a good stock but reads as a flat cream surface at 390; the margin rule
only earns its keep where the sheet has a wide margin. The ruling is the one cue that makes the page
a notebook without adding a container, a border, or a colour.

Scope notes:

- **a** is the fallback for a fixed screen whose cards cover the sheet (the recitation deck) or for a
  very low-end device where even one gradient layer matters. Do not use it for login, home, report,
  or teacher reading surfaces; they lose the material cue.
- **c** is for a wide sheet (≥1024) where the rule can sit 32px outside the 640 column. At 390 the
  8px binder rule is available and shown, but it is a small cue, not the default. It must not be
  moved into the 20px content gutter; at 8px it stays in the binder edge and is masked by nothing.
- Do not increase the rule alpha past 8.5% to "make it visible". 9.5% is already 1.205:1, over the
  target. If QA cannot see it, lower the pitch to 26px or check the display gamma; do not darken the
  line.
- Do not add grain to the cards. The smooth card on the grained desk is the material contrast; a
  grained card doubles the texture and flattens the hierarchy.
- Do not move the margin to 112px. It reads as a page border because the column is centred at 400.
  At 368 it sits 32px outside the writing, like a notebook margin.

## Files

- `app/public/design/paper-surface.html` — the study: three 390 densities, the 1440 sample, the
  behind-text test, the recipe summary.
- `docs/design/research/paper-surface.md` — this note.
