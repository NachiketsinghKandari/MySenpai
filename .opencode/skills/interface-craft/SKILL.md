---
name: Interface Craft
description: Use for any UI/UX work in this repo — pages, components, CSS, layout, typography, color, icons, motion, copy, empty/loading/error states, or screenshot review. Applies MySenpai's design decision register, removes visual/copy/interaction bloat, and requires a visual audit before finishing.
---

# Interface Craft

> Slop is design with no author: the statistical average of ten thousand interfaces, rendered cleanly.
> The fix is not more decoration. It is fewer, more deliberate decisions.

> **Direction superseded, 12 Dec 2026.** The design authority is now
> `docs/design/DECISIONS.md` — **Marigold & Ink**, a flame, no mascot. The Lamp & Leaf palette,
> diya, *Daily Leaf*, and Tara in this skill and in `references/mysenpai.md` are kept only as
> history. Use this skill for the craft principles and the audit method; use the register for
> colour, type, the mic, audio, paper, and copy.

This skill is the craft authority for MySenpai. Load it before changing anything a person sees,
reads, clicks, or hears. It applies to new work and to cleanup of existing work.

The project's direction is **Marigold & Ink**: a child's notebook on a warm desk, not a SaaS
landing page. Cream paper, near-black ink, one marigold action, jade for progress, brick for error.
A flame for the streak, a rounded-square mic, and a held completion card. The exact tokens and the
pass/fail gates are in `docs/design/DECISIONS.md`; the screen specs are in
`docs/design/stitch/`.

**Before editing, read `docs/design/DECISIONS.md` and `references/mysenpai.md`.** The register has
the locked decisions; the reference has the craft rules. Do not design from this summary alone.

## The design contract

Every screen must hold to these seven principles:

1. **One job.** One primary action. If two things compete for the first click, one is wrong.
2. **Information before decoration.** If an element carries no information, it is not there.
3. **Hierarchy through type, space, and contrast** — not through cards, pills, icons, shadows,
   or color. Those are the last tools, not the first.
4. **One accent, used semantically.** Gold is the primary action; jade is progress/landed;
   vermilion is recording/error. No new hue.
5. **Copy is an interface.** Plain verbs, specific nouns, no reassurance filler.
6. **Show what is needed now.** Defer the rest. Progressive disclosure beats a dashboard.
7. **The swap test.** If the logo were replaced with another ed-tech logo, would the page still
   make sense? If yes, it is not ours yet.

If a change violates one of these, stop and propose the quieter version. Do not add "just in
case" UI.

## Hard bans

These are defaults, not the Lamp & Leaf system. The authored exceptions are listed in
`references/mysenpai.md`; they are allowed **only** as specified there. A one-off copy of an
exception is not. The audit machine-checks three bans only — emoji, `Sparkles`, raw hex; the rest
are reviewed by eye and count as un-authored soft tells.

1. **Emoji as icons, bullets, or illustration.** No 🌱 📚 🌤️ ☀️ 🌼 ✨. Use the Lamp & Leaf SVG
   sprite in the prototype, a Lucide icon in the app, or nothing.
2. **`Sparkles` / ✨ as a generic "AI / magic / XP" signifier.** Name the real thing: streak,
   points, completed, next. XP belongs in the profile/report, not the home hero.
3. **Unmotivated gradients, colored glows, glassmorphism, blobs, doodles, rings, floating leaves,
   and stars.** The paper ruling, the body vignette, the single diya glow, and the completion
   flash are the only allowed atmospheric effects. They are not a license for gradient fills.
4. **Two or more primary actions in one view.** One gold action, maximum.
5. **The same destination linked twice above the fold.** One "Start / Continue" control per screen.
6. **Card-in-card, a card per paragraph, or border + shadow + tinted fill on the same static
   element.** One paper sheet per section. Use space and a hairline first.
7. **A new radius outside the Lamp & Leaf set.** 18–22px cards and sheets, 13px controls, 2px stamps,
   999px only chips and the mic. Do not put 999px on buttons, cards, or inputs.
8. **An ALL-CAPS label above every heading.** The stamped labels (`TODAY'S RECITATION`,
   `YOUR LAMP`, `ONE NEXT STEP`, `LANDED`, `SAID IT`) are allowed on named objects, not on every
   block. A heading is already a label.
9. **An arrow on every link and button.** An arrow means "this goes to another screen" or
   "continue". Use it on the one primary action, not on every row.
10. **AI-voice copy.** Motivational filler that does not change a decision: "A safe place to try",
    "Small steps every day", "You've got this", "No rush", "gentle focus", "Here's what landed",
    "Your one next step", "built from there". A brand line is allowed once; it is not the page
    heading.

## Avoid → do instead

| Instead of | Do |
| --- | --- |
| Emoji 🌱 | Lamp & Leaf SVG sprite or Lucide `Sprout`, or nothing |
| `✨ 240 XP` | `240 XP` in the profile; keep XP out of the home hero |
| Hero illustration with blobs and a speech bubble | The streak lamp + today card + last recitation |
| Three stat cards | One streak object + one line of facts |
| Four CTAs to the same session | One gold `Start: Question 1 of 6` |
| A card with icon + title + body + CTA | One paper sheet with a real heading and one action |
| A pill for every label | Chips only for answer points; text links elsewhere |
| A progress ring or seal | Six-node path rail and `4/6` |
| An eyebrow above every section | The stamped label only on the named object |
| Gradient hero | Paper, one gold CTA, one meaningful line |
| Hover lift on every card | Press ledge only on buttons; no hover lift on static sheets |
| Arrow on every button | Arrow on the one primary continue action only |
| A modal for a small choice | A bottom sheet for hint/type/streak; inline for small choices |
| "No sessions yet" + illustration | "No sessions yet. Start with one question." + one action |

## Before you code

1. **Write the job in one sentence.** "This screen helps a student start the assigned chapter."
   If you cannot, the screen is not ready.
2. **Inventory before inventing.** Check `references/mysenpai.md`, the prototype at
   `app/public/design/`, and the `--lamp-*` tokens in `app/src/learn.css`. Reuse the pattern. A new
   pattern needs a one-sentence reason.
3. **Sketch the hierarchy in plain text**, top to bottom. More than five blocks means cut.
4. **Choose the one memorable element.** Everything around it stays quiet. On home, it is the
   lamp. On the deck, it is the question. On the report, it is the headline.
5. **Apply the Chanel rule.** Before coding, remove one accessory from the sketch.

## While you code

### Tokens

- Use the Lamp & Leaf roles in `references/mysenpai.md`. The live set is `--lamp-*` in
  `app/src/learn.css`; `app/public/design/design.css :root` is the prototype; `app/src/styles.css`
  still carries the legacy palette (`--cream`, `--teal`, `--amber`, `--coral`) and is being
  migrated. Do not copy values from `styles.css` into new work.
- No raw hex, no ad-hoc radii, no one-off shadows in TSX.
- A new value needs a role name and a reason. Add it to the token set; do not scatter it.
- Current drift is whatever the audit reports; run it and do not copy numbers from this file. The
  target is the small, named Lamp & Leaf set.

### Type

- Two families: the serif display (`Iowan Old Style`/Palatino/Georgia) and the system sans. Serif
  for the voice; sans for the controls.
- Body 16px / 1.45. Inputs 16px to prevent iOS zoom. Meaningful copy never below 11px.
- Use the scale in `references/mysenpai.md`. One role per job, not a new size per component.
- Sentence case. Stamped labels are rare and uppercase; not every block.
- Scores, streaks, and fractions use the serif and `font-variant-numeric: tabular-nums`.

### Space and layout

- Mobile is the product. Reference 390×844; stress test 320×700 and 320×568.
- One action per screen. The primary action is above the fold at 390×844.
- Group with proximity. If two things belong together, put them closer; do not draw a box.
- Start with too much whitespace, then remove. Do not fill the viewport because it is there.
- The recitation deck does not scroll. Set `--app-height` from `visualViewport.height` with
  `100dvh` as the fallback; keep the mic dock visible above the safe area.
- Left-align by default. Centered everything is a template tell.
- 44×44px minimum targets. No horizontal overflow. Test 200% text zoom.

### Color

- Gold is the primary action. Jade is progress and landed points. Vermilion is recording, stamps,
  and errors. Paper and ink are the page.
- No new hue. No gradient fills. The dark jade surface belongs to the streak card and the
  celebration overlay, not ordinary cards.
- Body text contrast at least 4.5:1; large text at least 3:1. Never grey text on a colored fill.
- Never use color alone to carry meaning. Add a word, an icon, or a shape.

### Depth

- Use `--shadow-card` and `--shadow-lift` only. Buttons use the 3px colored ledge; press collapses
  it.
- One paper sheet per section. No card inside a card. No shadow on every nested element.
- Prefer a background shift and a hairline to a new shadow.
- No glassmorphism, no soft grey shadow under every card.

### Icons

- Use the existing set: the Lamp & Leaf SVG sprite in the prototype, Lucide in the app. Do not mix
  two icon languages on one surface.
- Sizes 16, 20, or 24. One icon per action, maximum.
- Icons support labels; they do not replace them. Decorative icons get `aria-hidden="true"`.
- If you cannot find a literal icon, use no icon. A vague icon is worse than a word.

### Motion

- Use the Lamp & Leaf motion tokens: press 90/220ms, card-enter 340ms, stamp 340ms, swipe 420ms,
  sheet 300ms, flash 300–380ms.
- Motion is a sentence: press, card enter, stamp, swipe, one flash. No ambient loop except the diya
  flame.
- One celebration per chapter (the *Daily Leaf*). Not per answer, not per page load.
- `prefers-reduced-motion: reduce` removes flashes, confetti, card flight, and the flame loop; 120ms
  fades remain. The interface must be complete without motion.
- Sound is synthesized, never while the mic is open. Mute kills all SFX; the visual celebration
  still plays.

### Copy

- Sentence case, active voice, plain verbs. "Save answer", not "Submit".
- One name per action through the whole flow. "Start: Question 1 of 6" → "Question 2 of 6" →
  "Finish" → "See my summary".
- Delete reassurance that does not change a decision. Keep instructions that prevent a mistake.
- Empty state: what is here, why, and the one thing to do next. Error: what happened and how to
  fix it. No apologies, no vague "Something went wrong".
- Read it aloud. If a teacher would not say it to a Class 7 student, rewrite it.
- Use "question", "point", "answer" as defined in `references/mysenpai.md`. Do not turn "question"
  into "exam" or "test".

### States

Design these before you call it done: loading, empty, error, success, disabled, focus, long text,
320px width, slow connection, keyboard-only, muted, reduced motion, and 200% text. A happy-path
screenshot is not a screen.

## After you code — definition of done

The canonical list is in `AGENTS.md` §Definition of done; do not keep a second version here. In
short: `cd app && npm run build`, `cd app && npm test`, screenshot at 390px and 1440px against the
prototype at `app/public/design/index.html`, run the audit, stay within budget, run the eight tests,
remove one accessory.

- **Audit scope:** every page is lazy-imported (`lazy(() => import(...))`), and the walker does not
  follow that import form. The default scan reaches the shell and stylesheets but no page. Pass
  `--page=<path>` for the screen you changed, or `--all` for the whole tree.
- **Budget:** 0 hard bans (emoji, `Sparkles`, raw hex); at most 2 un-authored soft tells per screen.
  Authored Lamp & Leaf exceptions are not tells.
- **The eight tests** — run all of them:
  - **Squint:** can you still see the hierarchy?
  - **Grayscale:** does it work without color?
  - **Swap-logo:** could this be any ed-tech product?
  - **Five-second:** can a new user say what the screen is for and what to click?
  - **Read-aloud:** does the copy sound like a person or a brochure?
  - **320px:** no horizontal scroll, no clipped text, no tiny targets.
  - **Keyboard-only:** is focus visible, is the order logical, is there any trap?
  - **Slow connection:** does the loading state say what is happening?

For a read-only second opinion, run `/design-review <path>`. It audits without editing.

## Review rubric

| Check | Fail |
| --- | --- |
| One job | Two competing actions, or no obvious next step |
| Hierarchy | Everything is the same size, weight, or container |
| Containment | Cards inside cards, or a card around a single sentence |
| Repetition | The same fact or destination appears twice above the fold |
| Decoration | An element that is not part of the Lamp & Leaf system |
| Type | A new size or weight outside the scale; meaningful copy below 11px |
| Color | A new hue, a gradient fill, or gold used as decoration |
| Copy | Filler, hedging, motivational poster voice, or two names for one action |
| States | Only the happy path exists |
| Access | Keyboard trap, invisible focus, contrast failure, motion not reduced |
| Responsiveness | Horizontal scroll, clipped text, or a desktop layout squeezed to 320px |
| Authorship | The page could belong to any AI ed-tech product |

## Stop conditions

Stop and reconsider if you are about to:

- add a new card variant, a new color, a new radius, a new font size, or a new shadow;
- put an icon or an uppercase eyebrow before every heading;
- add a reassurance paragraph because the screen feels empty;
- add a second gold action "so users have options";
- add a decorative illustration to make the page feel friendly;
- add an animation because the page feels static;
- add a gradient because the paper feels flat;
- add a card because the content needs grouping.

Empty is allowed. Quiet is allowed. Confident is the goal.

## References

- `references/ai-tells.md` — the tells, why they read generated, and the fix.
- `references/design-principles.md` — hierarchy, space, type, color, copy, motion, states.
- `references/mysenpai.md` — the Lamp & Leaf direction, tokens, screen rules, and migration state.
- `app/public/design/` — the clickable prototype; `design.css :root` is the token reference.
- `scripts/audit-ui.mjs` — static audit for hard bans, soft tells, and token drift.
