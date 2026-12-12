# Design foundation: Marigold & Ink

Status: chosen direction, 9 Dec 2026.
Branch: `design/foundation`.
Authority: the seven interface-craft principles stay. The palette, the streak
metaphor, and the completion metaphor are revised by the product owner.

## Why

The previous Lamp & Leaf palette read AI-generated. The product wants
Duolingo's clarity and energy without copying its green trade dress, and
Attio-style restraint without becoming a generic SaaS dashboard.

The old contract was coherent but mostly unshipped: two palettes, 37 teal
primary buttons, no completion state. Migrating before the chapter and doubt
journeys is cheaper than migrating after them.

## Chosen direction: A. Marigold & Ink

A child's notebook on a warm desk. Cream paper, near-black ink, marigold as the
single action, jade for progress, brick for error. Familiar Indian classroom,
not a SaaS landing page.

| Role | Value | Use |
|---|---|---|
| paper | `#F6EFDF` | page background |
| paper deep | `#EFE5D2` | pressed or recessed paper |
| surface | `#FFFDF7` | cards and sheets |
| ink | `#1C1B18` | primary text |
| ink soft | `#3E3A33` | secondary text |
| muted | `#5E5A50` | metadata, captions |
| action | `#F2B134` | primary fill only |
| action ink | `#1C1B18` | text on the action fill |
| action text | `#7A4E00` | action-coloured text on paper |
| progress | `#2F6B4F` | landed points, week strip |
| error | `#B3402E` | errors, recording, pending |
| line | `rgba(28, 27, 24, 0.14)` | hairlines |

The action colour is a **fill**, not small text. Marigold on paper fails
contrast; links use ink with an action underline, or `action text` when the
accent is needed. This was the first finding from the lab.

## What changed

- The streak is a seven-day strip, not a diya. The strip is information first:
  one lit day, the week's shape, and "3 weeks in a row".
- The Daily Leaf is retired. The completion moment is a held card: the chapter,
  "6 of 6", the week strip, and one next action. No leaf, no confetti inflation.
- The child and teacher surfaces share the palette. The teacher surface uses
  fewer accents and a denser layout; it does not get its own brand.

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

## What ships in the foundation pass

1. Tokens in `app/src/learn.css` and `app/src/styles.css`.
2. `.button-primary` becomes the marigold action; secondary actions become
   text links or quiet buttons.
3. The five student surfaces migrate first: login/join, home, learn/recite,
   report, upload.
4. The teacher surfaces inherit the tokens; their layout waits.
5. Audit at 390px and 1440px: 0 hard bans, at most 2 soft tells per screen.

## Duolingo reference

Use Duolingo as a **design language**, not a screenshot to copy: one action,
fixed shell, countable progress, immediate feedback, one completion moment.
Do not copy the green, the owl, the hearts, the league tiers, the confetti
composition, or the screen layout. The research synthesis in
`docs/research/duolingo-ux.md` and `docs/research/duolingo-clone/` is enough;
no screenshots are needed unless a specific interaction is ambiguous.

## Alternates

B. Tangerine & Teal and C. Cobalt & Chalk remain in
`app/public/design/palette-lab.html` for reference. They are not the chosen
direction.

## Next

1. Land the tokens and the primary-action rule.
2. Screenshot home, learn, recite, report, login at 390px and 1440px.
3. Fix the worst contrast and duplicate-action issues found by the audit.
4. Only then continue the chapter-to-recitation slice on the new shell.
