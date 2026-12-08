# MySenpai — project instructions

## Design authority

Before any UI/UX change — a page, component, CSS rule, layout, type choice, icon, motion, empty
state, or line of user-facing copy — load `.opencode/skills/interface-craft/SKILL.md`. It is the
project's design contract.

The direction is **Lamp & Leaf**: warm paper, deep ink, jade, gold, one vermilion stamp; a diya for
the streak, a six-card recitation deck, and *The Daily Leaf* completion. There is no separate
research brief; the reference is the prototype at `app/public/design/` (`design.css :root` holds the
intended tokens), and `.opencode/skills/interface-craft/references/mysenpai.md` is the enforcement
layer.

Non-negotiables:

- No emoji as icons or illustration. No `Sparkles`. No decorative blobs, doodles, gradients, or
  colored glows outside the Lamp & Leaf paper/glow/flash exceptions.
- One primary action per view. Never link the same destination twice above the fold.
- Use the Lamp & Leaf tokens, not raw hex, one-off radii, or new shadows in markup. The live set is
  `--lamp-*` in `app/src/learn.css` (paper `#f3ebdc`, ink `#17251f`, jade `#1f5c4d`, gold `#e0a63c`,
  stamp `#b64a35`); `app/public/design/design.css` is the prototype; `app/src/styles.css` still
  carries the legacy palette (`--cream`, `--teal`, `--amber`, `--coral`) and is being migrated.
  `references/mysenpai.md` documents the roles.
- Gold is the action; jade is progress; vermilion is recording/error. No new hue.
- Copy is plain, specific, and free of reassurance filler.
- Design loading, empty, error, disabled, focus, 320px, reduced-motion, muted, and 200% text
  states.

If a request conflicts with the contract, propose the quieter option and say why. Do not add
"just in case" UI.

For a read-only audit, run `/design-review <path>`. It loads this skill, runs the audit, and
proposes the smallest diff without editing files.

## Definition of done for UI work

This is the canonical list; `SKILL.md` points here rather than restating it.

1. `cd app && npm run build`
2. `cd app && npm test`
3. Screenshot at 390px and 1440px.
4. `node .opencode/skills/interface-craft/scripts/audit-ui.mjs --page=<changed page>`
5. Budget: 0 hard bans; at most 2 un-authored soft tells per screen. Authored Lamp & Leaf
   exceptions are not tells.
6. Run the eight-point review in `SKILL.md`.
7. Remove one accessory.

## Code clarity

`docs/architecture.md` owns the naming, adapter, and comment rules. Size is
ratcheted by `scripts/check_code_clarity.py`: a baselined file or function may
shrink but not grow, and new code stays under 800 lines per file and 60 lines per
function. Run it before a PR; update the baseline only after a shrink.

## Stack and scope

- `app/` — React 19, Vite, hand-written CSS across several stylesheets in `app/src/`
  (`styles.css`, `learn.css`, `mobile.css`, `recite-mobile.css`, `student-mobile.css`,
  `teacher-mobile.css`, `install.css`). No single stylesheet holds the design; `learn.css` holds
  the `--lamp-*` tokens.
- `api/` — FastAPI, SQLite/Turso. The voice path is
  `routers/live_tutor_ws.py` → `tutor/engine/tutor_processor.py` (turn loop) →
  `tutor/pedagogy/grading.py` (grading) → `tutor/pedagogy/coaching.py`
  (ladder/continuation) → `voice/cached_speech.py` (stored clips). One language profile
  per language lives in `tutor/language/`; external vendors live in
  `providers/<vendor>/` and implement `providers/contracts.py`, with
  `providers/registry.py` as the only selection point. `/ws/pipecat/sessions` is the
  only voice socket; browser providers are a text-only fallback inside it. See
  `docs/architecture.md`
  for the diagram and naming rules.
- All 13 pages in `app/src/pages/` are lazy-imported by `app/src/App.tsx`; there are no legacy
  pages. Routes: `/login`, `/signup`, `/join`, `/join/:token`, `/`, `/learn/:chapterId`,
  `/recite/:chapterId`, `/report/session/:id`, `/upload`, `/teacher`, `/teacher/upload`,
  `/teacher/chapters/:id`, `/teacher/classes/:id`, `/teacher/students/:id`,
  `/teacher/sessions/:id`.
- The audit walker at `.opencode/skills/interface-craft/scripts/audit-ui.mjs:91` resolves
  `from '…'` and `import '…'` but not the `import('…')` inside `lazy()`. Every page is lazy, so the
  default scan (29 files) reaches no pages; `--all` scans 62 files. Until the walker is fixed, pass
  `--page=<path>` for a page or `--all` for the whole tree.
