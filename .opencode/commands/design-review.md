---
description: Audit a screen or component against the Interface Craft design contract
---

Load `.opencode/skills/interface-craft/SKILL.md` before doing anything else.

Audit $ARGUMENTS against the contract. This is a read-only review: do not edit files yet.

1. Run `node .opencode/skills/interface-craft/scripts/audit-ui.mjs --page="$ARGUMENTS"` for the
   target. If no target was given, audit the live app and ask which screen to focus on.
2. Read the target and the styles it uses.
3. Report, in this order:
   - **Hard bans** — every emoji, `Sparkles`, decorative gradient/blob/doodle, raw hex, or
     duplicate primary action.
   - **Soft tells over budget** — the count and the exact lines. Do not flag the Lamp & Leaf
     stamps, paper cards, chips, diya glow, or *Daily Leaf* celebration; they are authored
     exceptions.
   - **One thing to delete** — the highest-leverage removal.
   - **One thing to keep** — the element that carries the product's voice.
   - **Smallest diff** — a short, concrete patch plan, not a redesign.
4. If the target is already clean, say so and name the one thing that still feels templated.

Do not propose new cards, new colors, new fonts, or new animation unless the audit proves they
are needed.
