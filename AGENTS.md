# MySenpai — project instructions

## Design authority

Before any UI/UX change — a page, component, CSS rule, layout, type choice, icon, motion, empty
state, or line of user-facing copy — load `.opencode/skills/interface-craft/SKILL.md`. It is the
project's design contract.

The direction is **Lamp & Leaf**: warm paper, deep ink, jade, gold, one vermilion stamp; a diya for
the streak, a six-card recitation deck, and *The Daily Leaf* completion. The source of truth is
`docs/research/ui-direction.md`; the prototype is `app/public/design/`.

Non-negotiables:

- No emoji as icons or illustration. No `Sparkles`. No decorative blobs, doodles, gradients, or
  colored glows outside the Lamp & Leaf paper/glow/flash exceptions.
- One primary action per view. Never link the same destination twice above the fold.
- Use the Lamp & Leaf tokens in `.opencode/skills/interface-craft/references/mysenpai.md`; no raw
  hex, one-off radii, or new shadows in markup.
- Gold is the action; jade is progress; vermilion is recording/error. No new hue.
- Copy is plain, specific, and free of reassurance filler.
- Design loading, empty, error, disabled, focus, 320px, reduced-motion, muted, and 200% text
  states.

If a request conflicts with the contract, propose the quieter option and say why. Do not add
"just in case" UI.

For a read-only audit, run `/design-review <path>`. It loads this skill, runs the audit, and
proposes the smallest diff without editing files.

## Definition of done for UI work

1. `cd app && npm run build`
2. Screenshot at 390px and 1440px.
3. `node .opencode/skills/interface-craft/scripts/audit-ui.mjs`
4. Budget: 0 hard bans, 0 un-authored tells. The Lamp & Leaf stamps, paper cards, and chips are
   allowed as specified.
5. Remove one accessory.

## Stack and scope

- `app/` — React 19, Vite, hand-written CSS in `app/src/styles.css`.
- `api/` — FastAPI, SQLite/Turso.
- `app/src/App.tsx` is the source of live routes. Pages not imported there are legacy; keep them
  out of the live design review until they are re-routed.
- The audit scans only files reachable from `App.tsx` by default. Use `--all` to include legacy
  pages and `--page=<path>` to audit one file.
