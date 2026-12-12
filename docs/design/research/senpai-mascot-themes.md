# Senpai companion: light and dark variants

Status: research draft, 9 Dec 2026. Branch: `design/foundation`.
Scope: the companion's two surface variants and its seven states. This is **not** an app theme.
Authority: `docs/design/stitch/stitch-global.md` (Marigold & Ink palette and rules),
`.opencode/skills/interface-craft/SKILL.md` and `references/mysenpai.md` (Lamp & Leaf contract).
Palette values are the Marigold & Ink set: paper `#F6EFDF`, paper-deep `#EFE5D2`,
surface `#FFFDF7`, ink `#1C1B18`, action `#F2B134`, progress `#2F6B4F`, error `#B3402E`.
The older `--lamp-*` values in `app/src/learn.css` are the migration source, not the target.

Companion brief: a small ink blob with paper eyes and a marigold tilak. It replaces the 72px
mic orb and shows idle, listening, checking, grading, speaking, mic off, and error.

---

## 1. Decision

**Canonical: dark-on-light.** Ink `#1C1B18` body, paper `#FFFDF7` eyes with ink pupils, marigold
`#F2B134` tilak. It sits on paper, surface, or paper-deep. This is the companion in the product.

**Focus: light-on-dark.** Paper `#FFFDF7` or paper-deep `#EFE5D2` body, ink eyes, marigold tilak.
It is allowed only when the companion sits on an ink `#1C1B18` or jade-night `#0F2B24` surface: a
full-screen listening overlay or a night-time focus mode. It is a **placement variant**, never a
user-selected app theme. The app stays paper.

The surface decides the variant. A container sets `data-surface="paper"` or `data-surface="ink"`
and the five tokens flip. There is no dark-mode switch in the product.

The stitch global prompt says "no mascot" to block a Duolingo owl. This mark is the mic's face,
not a character in the lesson: 72px, silent, one appearance per screen. It never becomes a tutor
persona, a reward creature, or a second voice.

---

## 2. The mark

| Part | Spec |
|---|---|
| Silhouette | One asymmetric ink blob, 54×48 inside a 72px box, small drip on the right. No outline, no gradient. |
| Eyes | Two paper ovals, 17×21, 22px apart, ink pupils. In the focus variant the ovals invert to ink with paper pupils. |
| Tilak | One marigold teardrop, 9×13, centred on the forehead, 2.5px above the eyes. The only gold in the mark. |
| Mouth | One 2px line in the eye colour. A curve for idle, an oval for speaking, closed arcs for mic off. |
| State ring | 2px, 77px diameter at 96px, 8px clear of the body. Only listening, speaking, mic off, and error get a ring. |
| Badge | One 21px paper disc at the lower right. One glyph: waveform, tick, mic slash, or exclamation. Never two badges. |
| Pencil | Grading only. Paper-deep body, ink outline, graphite tip. Never gold. |
| Clear space | 12px on all sides. Minimum 48px for the full mark; below 64px drop the badge, below 40px use the ring or the label alone. |

The body does not blink, bob, breathe, or float on its own. The face changes only when the state
changes. This is the same rule as the app: no ambient loop except the diya flame, and the
companion is not the diya.

---

## 3. Colour tokens

Set the tokens on the **surface that hosts the companion**, not on the SVG, so the face, ring, and
label share one scope. The five core tokens are the first five rows; the rest support the mark.

| Token | Paper surface (canonical) | Ink surface (focus) | Role |
|---|---|---|---|
| `--senpai-body` | `#1C1B18` ink | `#FFFDF7` paper | Blob silhouette |
| `--senpai-eye` | `#FFFDF7` paper | `#1C1B18` ink | Eye patch, mouth, brows |
| `--senpai-pupil` | `#1C1B18` ink | `#FFFDF7` paper | Pupil / catchlight |
| `--senpai-tilak` | `#F2B134` marigold | `#F2B134` marigold | The only gold |
| `--senpai-ring` | `#2F6B4F` jade | `#2F6B4F` jade | Speaking / progress ring |
| `--senpai-ring-brick` | `#B3402E` brick | `#B3402E` brick | Listening, mic off, error |
| `--senpai-ring-halo` | `transparent` | `#EFE5D2` paper-deep | Keeps jade at 3:1 on ink |
| `--senpai-keyline` | `#1C1B18` ink | `#1C1B18` ink | Tilak edge, badge edge, pencil |
| `--senpai-badge-bg` | `#FFFDF7` surface | `#EFE5D2` paper-deep | Badge disc |
| `--senpai-badge-line` | `#1C1B18` ink | `#1C1B18` ink | Badge keyline |
| `--senpai-detail` | `#1C1B18` ink | `#FFFDF7` paper | Ellipsis and small marks |
| `--senpai-label` | `#1C1B18` ink | `#FFFDF7` paper | State label |
| `--senpai-caption` | `#5E5A50` muted | `#EFE5D2` paper-deep | State copy |

Why paper, not surface, for the focus body: surface is the card colour, and on ink the brightest
paper reads as the companion stepping forward. Paper-deep is the quieter alternative for a large
overlay or a secondary companion. Both are tested in §4.

Rules:

- The five core tokens never change **hue** between variants; they swap values. No new hue.
- The tilak is the only gold. No gold body, gold ring, gold badge, gold pencil, or gold label.
- The jade ring means speaking/progress. It is not a button and never contains a label.
- Brick means recording, mic off, and error. Listening uses the brick ring because the mic is
  live; the waveform badge and the word "Listening" separate it from off and error.
- The state label is always ink on paper and paper on ink. The ring and badge carry the state
  colour, so colour is never the only cue.
- The focus variant is only valid on ink or jade-night. Paper body on paper is invisible (1.07:1)
  and is a placement error, not a contrast tweak.

---

## 4. Contrast, measured

WCAG 2.x relative luminance. Text needs 4.5:1; rings, eyes, and glyphs need 3:1.

| Pair | Ratio | Need | Result |
|---|---|---|---|
| Ink face on paper `#F6EFDF` | 15.03:1 | 4.5 | Pass |
| Ink face on surface `#FFFDF7` | 16.93:1 | 4.5 | Pass |
| Ink face on paper-deep `#EFE5D2` | 13.78:1 | 4.5 | Pass |
| Paper eye on ink body | 16.93:1 | 3.0 | Pass |
| Ink pupil on paper eye | 16.93:1 | 3.0 | Pass |
| Focus paper body on ink | 16.93:1 | 3.0 | Pass |
| Focus paper body on jade-night | 14.84:1 | 3.0 | Pass |
| Focus paper-deep body on ink | 13.78:1 | 3.0 | Pass |
| Focus paper-deep body on jade-night | 12.08:1 | 3.0 | Pass |
| Focus ink eye on paper body | 16.93:1 | 3.0 | Pass |
| Focus paper pupil on ink eye | 16.93:1 | 3.0 | Pass |
| Tilak gold on ink body | 9.11:1 | 3.0 | Pass |
| Tilak gold on paper eye/body | 1.86:1 | 3.0 | **Fail** — needs the ink keyline |
| Tilak gold on paper-deep body | 1.51:1 | 3.0 | **Fail** — needs the ink keyline |
| Label ink on paper | 15.03:1 | 4.5 | Pass |
| Label paper on ink | 16.93:1 | 4.5 | Pass |
| Label jade on paper | 5.49:1 | 4.5 | Pass |
| Label brick on paper | 4.97:1 | 4.5 | Pass |
| Label muted on paper | 6.00:1 | 4.5 | Pass |
| Label jade on ink | 2.74:1 | 4.5 | **Fail** — do not use jade text on ink |
| Label brick on ink | 3.03:1 | 4.5 | **Fail** — passes 3:1 non-text only |
| Label muted on ink | 2.50:1 | 4.5 | **Fail** — use paper-deep |
| Jade ring on paper | 5.49:1 | 3.0 | Pass |
| Jade ring on ink | 2.74:1 | 3.0 | **Fail** — needs the paper-deep halo |
| Jade ring on paper-deep | 5.04:1 | 3.0 | Pass (the halo fix) |
| Brick ring on ink | 3.03:1 | 3.0 | Pass (non-text only) |
| Brick mark on paper-deep badge | 4.55:1 | 4.5 | Pass |
| Paper-deep halo on ink | 13.78:1 | 3.0 | Pass |

### Fails and fixes

1. **Gold tilak on the focus body, 1.86:1.** Add a 1.5px ink keyline around the same teardrop
   (`--senpai-keyline`). Gold to keyline is 9.11:1 and keyline to paper is 16.93:1, so the shape
   boundary is strong. Deep gold `#C98A00` still fails (2.90:1 on paper, 2.36:1 on paper-deep);
   do not use it alone.
2. **Jade ring on ink, 2.74:1.** Put a 7px paper-deep halo under the 2px jade ring. Jade to
   paper-deep is 5.04:1 and the halo to ink is 13.78:1. No lighter jade value, no new hue.
3. **Jade, brick, and muted labels on ink all fail AA text.** The night label is paper or
   paper-deep; the ring and badge carry the state colour. The same rule already exists for
   colour-blind safety: a word and a shape, not colour alone.
4. **Paper body on paper is 1.07:1.** The focus variant is only legal on ink or jade-night. A dark
   card inside the paper app is a placement error even if the face itself is high contrast.
5. **Eye paper on the paper page is 1.0:1.** It never sits directly on the page; the ink body
   always bounds it. Do not outline the eye to "fix" a non-pair.

---

## 5. The seven states

| State | Eyes / mouth | Ring | Badge / mark | Label (child-facing) | Motion |
|---|---|---|---|---|---|
| Idle | Open, small curve | None | None | "Tap to answer" (in app) | None |
| Listening | Wide, small open mouth | 2px brick | Five-bar brick waveform on a paper disc | "Listening" | One 1.2s opacity pulse while live; static under reduced motion |
| Checking | Pupils up, flat mouth | None | Three dots above the head | "Checking your answer…" | None; no loop |
| Grading | Pupils down, small smile | None | Paper-deep pencil + jade tick disc | "Marking what landed" | Tick draws in 180ms; appears under reduced motion |
| Speaking | Open, open mouth | 2px jade | None (mouth is the second cue) | "Senpai is reading" | None; ring does not pulse |
| Mic off | Closed arcs, flat mouth | 2px brick | Mic with a brick slash | "Mic off"; quiet "Type instead" | None |
| Error | Worried brows, pupils up, frown | 2px brick | Brick exclamation | "Could not hear you. Try again." | None; no shake |

Notes:

- Grading is a brief transition state between checking and the result, not a button. The tick
  means "landed", not "score"; there is no number in the mark.
- Listening is recording, so it borrows the mic's brick role. Off and error are also brick; the
  waveform, slash, and exclamation are the shape differences, and every state has a word.
- The ring is 2px at 96px and uses a non-scaling stroke so it stays readable when the component
  shrinks. Below 64px drop the badge; below 40px use the ring or the label alone.
- The companion has no idle blink, float, or bob. The one recording pulse is the only loop, and it
  stops the moment the mic closes. Reduced motion makes the bars and tick static.
- The theme swap is a 120ms colour fade. Reduced motion removes it; the mark is complete without
  motion.

---

## 6. Placement

| Surface | Variant | Allowed |
|---|---|---|
| Paper, surface, paper-deep cards | Dark-on-light | Yes — canonical |
| Ink `#1C1B18` full-screen overlay | Light-on-dark, paper body | Yes — focus |
| Jade-night `#0F2B24` overlay | Light-on-dark, paper or paper-deep body | Yes — focus |
| Ink card inside a paper page | None | **No** — this is the banned "dark card" |
| Global app theme or dark-mode switch | None | **No** — the app stays paper |
| Gold body, gold ring, gold badge | None | **No** — gold is the tilak only |
| Brick face, eyes, or mouth | None | **No** — brick is ring/badge only |
| Paper body on paper | None | **No** — no silhouette |

Canonical placements: the recitation card's answer zone (replacing the 72px mic orb), the report,
the summary, and paper empty states.

Focus placements: a full-screen listening overlay on ink or jade-night, or a night-time focus mode
if one ships. The focus mode is a full-screen surface, not a theme; it does not invert the app bar,
cards, or teacher surfaces. If the companion appears on the Daily Leaf overlay, it uses the focus
variant; it still does not earn a second celebration.

---

## 7. CSS

```css
.senpai-surface {
  /* Canonical: dark-on-light */
  --senpai-body: #1c1b18;
  --senpai-eye: #fffdf7;
  --senpai-pupil: #1c1b18;
  --senpai-tilak: #f2b134;
  --senpai-ring: #2f6b4f;
  --senpai-ring-brick: #b3402e;
  --senpai-ring-halo: transparent;
  --senpai-keyline: #1c1b18;
  --senpai-badge-bg: #fffdf7;
  --senpai-badge-line: #1c1b18;
  --senpai-detail: #1c1b18;
  --senpai-label: #1c1b18;
  --senpai-caption: #5e5a50;
}

.senpai-surface[data-surface="ink"] {
  /* Focus: light-on-dark, only on ink or jade-night */
  --senpai-body: #fffdf7;
  --senpai-eye: #1c1b18;
  --senpai-pupil: #fffdf7;
  --senpai-tilak: #f2b134;
  --senpai-ring: #2f6b4f;
  --senpai-ring-brick: #b3402e;
  --senpai-ring-halo: #efe5d2;
  --senpai-keyline: #1c1b18;
  --senpai-badge-bg: #efe5d2;
  --senpai-badge-line: #1c1b18;
  --senpai-detail: #fffdf7;
  --senpai-label: #fffdf7;
  --senpai-caption: #efe5d2;
}

.senpai {
  display: block;
  width: 72px;
  height: 72px;
  --senpai-state-ring: transparent;
  --senpai-state-halo: transparent;
}

.senpai[data-state="listening"],
.senpai[data-state="off"],
.senpai[data-state="error"] {
  --senpai-state-ring: var(--senpai-ring-brick);
  --senpai-state-halo: var(--senpai-ring-halo);
}

.senpai[data-state="speaking"] {
  --senpai-state-ring: var(--senpai-ring);
  --senpai-state-halo: var(--senpai-ring-halo);
}

.senpai-label {
  color: var(--senpai-label);
}

.senpai-caption {
  color: var(--senpai-caption);
}
```

Implementation notes:

- One inline SVG, seven state groups. The ring, blob, tilak, face, and badge are separate groups;
  the state swaps the face group and the badge, not the whole drawing.
- The ring is always present in the SVG and reads `--senpai-state-ring`; idle, checking, and
  grading resolve it to `transparent`. The halo circle is behind it and resolves to
  `--senpai-state-halo`. This keeps one geometry and one state selector.
- The tilak and badge use `--senpai-keyline` as their stroke in both variants. On the ink body the
  stroke merges with the body; on the paper body it is the required edge. Same shape, no branch.
- Make the SVG `aria-hidden="true"`; the visible label and the state copy carry the meaning. Put
  the state in a polite live region when it changes; do not announce every idle render.
- Do not put the tokens on `:root`. A page-level `data-surface="ink"` would turn every mascot,
  ring, and label on the page; the variant belongs to the local surface.

---

## 8. Never

- A dark card inside the paper app. The focus variant is for a full-screen surface, not a tile.
- A global dark theme, a dark-mode switch, or inverted app chrome.
- A gold body, gold ring, gold badge, gold pencil, or gold state label. Gold is the tilak.
- A brick face, brick eyes, or a red mouth. Brick is the ring and badge.
- A paper body on paper, surface, or paper-deep. The silhouette disappears.
- A second hue, a gradient, a glow, a shadow, or a texture on the mark.
- An idle blink, bob, float, or breathing loop.
- Colour as the only state cue. Every state keeps its word and its shape.
- The companion speaking in its own voice, earning XP, or holding a second celebration.

---

## 9. Demo

`app/public/design/senpai-mascot-themes.html` is the self-contained sheet: inline SVG, CSS, and
JS, no external assets, no emoji, no `console.log`. The Paper / Ink toggle flips the surface tokens
on the stage and repeats all seven states on the chosen surface. The token table reads the resolved
custom properties from the stage, so the swap is visible in values as well as in the mark.

The demo stage is a full-width surface band, not a card. It is labelled as a preview so no one
copies it into the app as an ink card.
