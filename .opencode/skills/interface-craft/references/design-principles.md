# Design principles that survive the hype cycle

The purpose of this reference is to turn "make it look good" into decisions you can make,
explain, and review. It is deliberately small. If a rule does not help someone read, decide, or
act, it does not belong here.

> The project's authored system (Lamp & Leaf) is the exception budget. Where a principle below
> conflicts with `mysenpai.md`, the project spec wins.

## 1. Start with the job, not the layout

A screen is not a container for components. It is a step in someone's day.

Before choosing a grid, write:

- **Who** is here? (A Class 7 student before school, on a phone, on a slow connection.)
- **What are they trying to do?** (Start the assigned chapter, or check what they missed.)
- **What is the one action?** (Continue reciting.)
- **What can they safely ignore?** (Everything else.)

Then design the shortest path to the action. Refactoring UI's first rule is "start with a
feature, not a layout" for the same reason: layout-first thinking produces a page that displays
everything and decides nothing.

**Check:** can you say the job in one sentence without naming a component?

## 2. Hierarchy is everything

Not all elements are equal. If everything is 16px, semibold, and inside a card, nothing leads.

Use, in order:

1. **Size** — the fastest signal. A 2× jump is clearer than a 1.2× jump.
2. **Weight** — 400 vs 700. Avoid the timid 400/600 pair.
3. **Contrast** — full ink for the thing, muted ink for the support.
4. **Space** — more space around the important thing isolates it.
5. **Color** — last, and semantically.

De-emphasize to emphasize. Often the fix is not making the important thing louder; it is making
the surrounding things quieter.

**Check:** squint at the screen. Can you still see the title, the action, and the grouping? If
everything turns into one grey block, the hierarchy is flat.

## 3. Space is a material

- Start with too much whitespace, then remove. The reverse is harder.
- Use proximity to group. Two things that belong together should be closer to each other than
  to their neighbors. If you need a box to show the grouping, the spacing is probably wrong.
- Use a scale: 4, 8, 12, 16, 24, 32, 48, 64, 96.
- Vary density. A dense list beside an airy statement reads as designed; identical padding
  everywhere reads as generated.
- Do not fill the viewport because it is there. A short page is allowed.

**Check:** hide every border and shadow. Does the page still group correctly? If not, fix the
spacing before adding the border back.

## 4. Typography carries the voice

- Two families maximum. One display face with a point of view; one readable UI/body face.
- One type scale. Use the project's scale; if it has more than six steps, assign each to a role
  rather than inventing a size per component.
- Body 16–18px. Line length 45–75 characters. Line-height 1.45–1.65 for body, 1.1–1.25 for
  display.
- Weight extremes create contrast: 400 vs 700. Three weights maximum per screen.
- Sentence case. All-caps only for the system's stamped labels, never for every section.
- Do not accent one word in a headline with italic, color, or a highlighter unless the word is
  the actual point. If every headline has a highlighted word, none of them do.
- Numbers in scores and tables should be tabular so they do not jitter.

**Check:** read the page at arm's length. Can you tell the title, section headings, body, and
metadata apart without color?

## 5. Color is semantic

Give every color a job:

- **Ink** — primary text.
- **Muted ink** — secondary text, metadata.
- **Rule** — hairlines, dividers, borders.
- **Surface** — page, recessed panel, overlay.
- **Action** — the one interactive accent (links, primary button).
- **Attention** — marks, corrections, "look here".
- **Correct** — completed / right.
- **Warning** — something needs a decision.

Rules:

- One primary accent, plus semantic state colors. The primary should touch no more than about 10%
  of the pixels; state colors appear only when the state exists.
- Never use a color because it "fills" a surface. A tinted card is not hierarchy.
- Body text contrast at least 4.5:1; large text at least 3:1.
- Never grey text on a colored fill; use a darker shade of the fill's hue.
- Never rely on color alone. Add a word, an icon, or a shape.
- Test in grayscale. If the meaning disappears, the color was doing too much.

**Check:** name the job of every color on the screen. If you cannot, delete it.

## 6. Depth is for overlays, not decoration

A shadow answers a question: what is above what? If nothing is above anything, there is no
shadow.

- Prefer a background shift and a hairline to a new shadow. Use the system's card shadow token
  where a paper sheet needs lift.
- Use one card shadow token and one overlay shadow token; no new shadow per component.
- Static cards may use the system's paper-lift token. They do not get a different shadow per
  component.
- Fewer borders. If a border and a background shift do the same job, keep one.
- Do not use a border + shadow + tinted fill on the same element. Pick one.

**Check:** turn every shadow off. Does the page still read? If yes, the shadows were decoration.

## 7. Spend your boldness in one place

A page with five loud elements has no loud element. Choose the one thing you want remembered:
a large chapter title, a single red mark, a photograph, a question, a score. Make everything
else quiet and disciplined.

Chanel's rule applies to interfaces: before leaving the house, look in the mirror and remove one
accessory. The same rule catches most AI bloat: the extra badge, the extra icon, the extra card,
the extra reassurance line.

**Check:** what is the one thing you remember after looking away? If you cannot answer, there is
no focal point; if you answer "the gradient", the decoration won.

## 8. Progressive disclosure

Show only what is needed for the current step. Defer advanced or rare options to a secondary
screen, an expandable section, or a detail page.

- The initial view should contain the core task, not every feature that exists.
- The path to the rest must be obvious and labeled with what is behind it.
- Two levels are usually enough. Three or more gets lost.
- Do not hide the action itself. Hide the options.

**Check:** count the controls on the screen. Which ones are needed before the first decision?
The rest are candidates for disclosure.

## 9. Motion explains change

Motion has three legitimate jobs:

1. **State change** — a panel opened, an answer was saved, a step completed.
2. **Attention** — direct the eye to the thing that changed.
3. **Character** — a small, consistent signature, used sparingly.

Rules:

- 120–200ms for state changes; ease-out for entrances, ease-in for exits.
- One orchestrated moment per page, maximum. A page-load sequence beats scattered effects.
- No fade-and-slide-up on every section. No hover lift on static cards.
- No infinite decorative animation.
- Respect `prefers-reduced-motion: reduce`; the interface must be complete without motion.

**Check:** for every animation, name the state it communicates. If you cannot, delete it.

## 10. Copy is design

Words are not decoration around the interface. They are the interface.

- Write from the user's side: "Save answer", not "Submit".
- Use one name per action through the flow: "Publish" → "Published".
- Be specific. "6 questions about Nutrition in Plants" beats "Let's learn something new".
- Delete reassurance that does not change a decision. Keep instructions that prevent a mistake.
- Empty state: what is here, why, and the one thing to do next.
- Error: what happened, why, and how to fix it. No apologies, no vague "Something went wrong".
- Sentence case, active voice, plain verbs. No exclamation marks unless a person is shouting.
- Read it aloud. If a teacher would not say it to a Class 7 student, rewrite it.

**Check:** cover the visuals. Does the copy alone tell you what this screen is for and what to do?

## The eight-point review

Run this before calling a UI change done:

1. **Squint** — is the hierarchy still visible?
2. **Grayscale** — does it work without color?
3. **Swap the logo** — could this be any product in the category?
4. **Five seconds** — can a new user say what it is for and what to click?
5. **Keyboard** — tab through it. Is focus visible? Is the order logical? Any trap?
6. **320px** — no horizontal scroll, no clipped text, no tiny tap targets.
7. **Slow connection** — does the loading state explain what is happening?
8. **Read aloud** — does the copy sound like a person or a brochure?

## Sources and further reading

- Refactoring UI, Adam Wathan & Steve Schoger — hierarchy, spacing, type, color, depth, fewer
  borders, empty states.
- Dieter Rams, [Ten principles for good design](https://www.vitsoe.com/us/about/good-design) —
  useful, unobtrusive, honest, thorough, as little design as possible.
- Nielsen Norman Group, [Progressive disclosure](https://www.nngroup.com/articles/progressive-disclosure/),
  [The aesthetic-usability effect](https://www.nngroup.com/articles/aesthetic-usability-effect/).
- Anthropic, [`frontend-design` skill](https://github.com/anthropics/skills/tree/main/skills/frontend-design) —
  restraint, self-critique, typography, writing in design.
- W3C, [WCAG contrast minimum](https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html).
- MDN, [`prefers-reduced-motion`](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion).
