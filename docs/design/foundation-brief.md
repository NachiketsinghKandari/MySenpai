# Design foundation: reopening the palette

Status: exploration, 9 Dec 2026.
Branch: `design/foundation`.
Authority: the seven interface-craft principles stay. The palette and the streak
metaphor are reopened by the product owner.

## Why

The current Lamp & Leaf palette reads AI-generated to the product owner. The
product wants Duolingo's clarity and energy without copying its green trade
dress, and Attio-style restraint without becoming a generic SaaS dashboard.

The contract is coherent but mostly unshipped: two palettes, 37 teal primary
buttons, no completion state. Migrating before the chapter and doubt journeys
is cheaper than migrating after them.

## What stays

- One job, one primary action.
- Information before decoration.
- Hierarchy through type, space, and contrast.
- One accent used semantically; colour never carries meaning alone.
- Copy is an interface.
- Every state is designed: loading, empty, error, disabled, focus, 320px,
  reduced motion, muted, 200% text.
- No emoji, gradients, glassmorphism, blobs, or decorative illustration.
- 44px targets, no horizontal overflow, the swap test.

## What is open

- The palette.
- The streak mark: a diya, a seven-day strip, or another object.
- The completion metaphor: a leaf, a plain card, or something quieter.
- The child/teacher tone split: one palette, different density.

## Three directions

### A. Marigold & Ink

A child's notebook on a warm desk. Cream paper, near-black ink, marigold as the
single action, jade for progress, brick for error. Familiar, Indian classroom,
not a SaaS landing page.

| Role | Value |
|---|---|
| paper | `#F6EFDF` |
| surface | `#FFFDF7` |
| ink | `#1C1B18` |
| muted ink | `#5E5A50` |
| action | `#F2B134` |
| progress | `#2F6B4F` |
| error | `#B3402E` |

Button: ink text on marigold. Risk: closest to the current direction, so it may
read as a refinement rather than a reinvention.

### B. Tangerine & Teal

A bright playground, not a cartoon. Warm white, deep plum ink, tangerine as the
action, teal for progress, cobalt as a secondary, red for error. The most
Duolingo-like energy without the green.

| Role | Value |
|---|---|
| paper | `#FFF8F0` |
| surface | `#FFFFFF` |
| ink | `#23202B` |
| muted ink | `#625D6B` |
| action | `#E85D04` |
| progress | `#0E7C66` |
| error | `#C62828` |
| secondary | `#3A5CCC` |

Button: ink text on tangerine. Risk: too many hues if the secondary is used
without discipline.

### C. Cobalt & Chalk

A quiet studio. Chalk white, charcoal ink, cobalt as the action, green for
progress, amber for a highlight, red for error. The most Attio-like: crisp,
professional, calm.

| Role | Value |
|---|---|
| paper | `#F6F5F2` |
| surface | `#FFFFFF` |
| ink | `#1A1A1A` |
| muted ink | `#5C5C5C` |
| action | `#1F4FD8` |
| progress | `#0F7B5A` |
| error | `#C0392B` |
| highlight | `#E0A100` |

Button: white text on cobalt. Risk: reads like a professional tool, not a
child's tutor; the voice and the character have to carry the warmth.

## How we choose

- Contrast: body text 4.5:1, large text 3:1, button text checked.
- Child test: can a seven-year-old point to the one action and say what happens?
- Teacher test: does it read as a tool a teacher would trust with a class?
- Swap test: replace the logo; does the page still look like MySenpai?
- Grayscale: does the hierarchy survive without colour?
- 390px and 1440px: no overflow, no clipped text, the action above the fold.
- AI-tell test: no purple gradient, no glass card, no floating blob, no
  sparkle, no generic dashboard.

## Next

1. Review `app/public/design/palette-lab.html`.
2. Pick one direction, or mix named roles from two.
3. Write the chosen tokens into `app/src/learn.css` and update
   `references/mysenpai.md`.
4. Migrate the five student surfaces first: login/join, home, learn/recite,
   report, upload.
5. Audit at 390px and 1440px before the chapter-to-recitation slice continues.

The streak mark and the completion metaphor are decided in the same review, not
before it.
