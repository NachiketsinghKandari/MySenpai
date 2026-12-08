---
description: Audit a screen or component against the Interface Craft design contract
---

Load `.opencode/skills/interface-craft/SKILL.md` before doing anything else.

Audit $ARGUMENTS against the contract. This is a read-only review: do not edit files yet.

1. Run `node .opencode/skills/interface-craft/scripts/audit-ui.mjs --page="$ARGUMENTS"` for the
   target. If no target was given, ask which screen to focus on.
   `--page` is required for a single page: every page is lazy-imported, and the walker does not
   follow `import('…')`, so the default scan reaches no pages. Use `--all` only when you want the
   whole tree's drift.
2. Read the target and the styles it uses.
3. Report, in this order:
   - **Hard bans** — emoji, `Sparkles`, and raw hex in markup. These are the only findings the
     audit marks hard.
   - **Soft tells over budget** — the count and the exact lines, budget at most 2 per screen. A
     duplicate link destination and a second gold/primary CTA are soft, not hard. Run the eight
     tests from `SKILL.md` (squint, grayscale, swap-logo, five-second, read-aloud, 320px,
     keyboard-only, slow connection) and report the ones the screen fails. Do not flag the Lamp &
     Leaf stamps, paper cards, chips, diya glow, or *Daily Leaf* celebration; they are authored
     exceptions.
   - **CSS drift** — gradients, font sizes, hex, radii, shadows, pill radii, uppercase transforms.
     Compare them to the `--lamp-*` roles in `app/src/learn.css` and the prototype.
   - **One thing to delete** — the highest-leverage removal.
   - **One thing to keep** — the element that carries the product's voice.
   - **Smallest diff** — a short, concrete patch plan, not a redesign.
4. If the target is already clean, say so and name the one thing that still feels templated.

Do not propose new cards, new colors, new fonts, or new animation unless the audit proves they
are needed.
