# AI tells: the visual and verbal fingerprint

This is the reference behind the skill's hard bans. The point is not to ban every item on the
list forever. Every item is a legitimate choice for some brief. The problem is that these choices
arrive **by default**, regardless of the product, the audience, or the job. That is what makes a
page read as generated: not ugliness, but the absence of an author.

> This is a field guide, not the project's law. The Lamp & Leaf direction in `mysenpai.md` makes a
> few deliberate exceptions — paper cards, stamped labels, chips, the diya glow, the login's
> "out loud." accent, and the *Daily Leaf* celebration. Those are allowed as specified. Do not
> "fix" them by the general rules.

## Why it happens

Language models predict the most probable next token. Ask for "a clean, modern app" and the most
probable answer is the statistical centre of the training data: a warm cream page, Inter, a
centred hero, a badge, two buttons, three rounded cards, a soft grey shadow, and an emoji or a
sparkle. The model is not out of ideas. It has no reason to choose the interesting edge of the
distribution unless a person gives it one.

Designers call this **distributional convergence**. Anthropic's own write-up names the result:
the "AI slop" aesthetic. The fix is not a better model. It is direction: a named visual world,
a small token system, explicit defaults to avoid, real content, and a screenshot review.

The effect compounds because the generated pages become new training data. The average gets
more average.

## The measurement

Adrian Krebs scored 1,590 Show HN landing pages with Playwright against sixteen deterministic
DOM/CSS patterns. The result:

- **22%** triggered four or more patterns ("heavy")
- **32%** triggered two or three ("mild")
- **46%** triggered zero or one ("clean")

More than half of the sample carried the fingerprint. The practical target for this repo is
stricter than the sample: **zero hard bans and at most two soft tells per screen**.

## The tells

### Typography

| Tell | Why it reads generated | Instead |
| --- | --- | --- |
| Inter, Roboto, or the system sans at every size | It is the default in every builder and component library; it signals no choice was made | Pick one display face with a point of view and one body face. Use weight and size contrast. |
| Space Grotesk, Instrument Serif, Geist as the "creative" choice | These are the next most likely tokens; the model swapped one default for another | Choose a face that belongs to this product's world, not the current AI portfolio. |
| One serif italic word in an otherwise sans headline | The "editorial accent" is a template move | Let the whole headline carry the voice, or use no accent. |
| Only 400 and 600 weights | Timid contrast reads as default | Use real extremes (400 vs 700/800) or stay consistently light. |
| ALL-CAPS tracked eyebrow above every section | It is template chrome; it labels what the heading already labels | Keep a stamped label for a named object, not every section. Use a real heading first. |
| Middle-dot meta strings: `A · B · C` | A generated shorthand for "metadata" | Use a sentence, a rule, or separate lines with labels. |
| Numbered markers `01 / 02 / 03` on non-sequential content | Numbers imply sequence; generated pages use them as decoration | Number only real steps, ranks, or timelines. |

### Color and surface

| Tell | Why it reads generated | Instead |
| --- | --- | --- |
| Indigo/violet/purple gradient, especially on a hero or button | The safest "modern SaaS" choice in the training data | One semantic accent on a flat surface. |
| Warm cream + terracotta as the "sophisticated" palette | Now the second-order default; it reads as a designed persona rather than a product | Choose a palette from the product's actual materials: paper, ink, red pen, blackboard. |
| Gradient text | Decoration standing in for hierarchy | Solid ink; use size and weight. |
| Colored glows and colored box-shadows | A cheap way to add "depth" without a light source | Flat surfaces; one overlay shadow only. |
| Glassmorphism over blurred blobs | A 2022 trend that became an LLM default | Opaque paper, hairline rules. |
| Accent used on borders, badges, icons, links, and buttons at once | The accent has no job, so it does every job | One accent, one meaning, under 10% of pixels. |
| Permanent dark mode with one acid accent | The "developer tool" default; often fails contrast | Choose light or dark from the context, not from fashion. |
| Grey body text on a colored fill | Generated themes routinely fail contrast | Use a darker shade of the fill's hue, or switch to a neutral surface. |

### Layout and components

| Tell | Why it reads generated | Instead |
| --- | --- | --- |
| Centered hero with a pill badge, headline, subhead, and two buttons | The most common landing-page skeleton | Left-aligned page with one action and one supporting line. |
| Three identical feature cards with an icon on top | The "features" section is a reflex | One strong section, or a list with real differences. |
| One border radius on every element | No hierarchy; everything is equally soft | Radius roles, not one value: 18–22px cards/sheets, 13px controls, 2px stamps, 999px chips/mic (Lamp & Leaf). |
| The same soft grey shadow under every card | No light source, no elevation logic | One card shadow token, not a different shadow per component; no shadow on nested elements. |
| Colored left border on a card or quote | A very reliable AI tell | Use a heading, a rule, or nothing. |
| Card inside a card | Containment without meaning | One surface; use spacing and a hairline. |
| Stat banner row: three big numbers with small labels | The dashboard reflex; numbers without a decision | One sentence with the numbers that matter, or a table. |
| Sidebar or nav with emoji icons | Emoji as a shortcut for "friendly" | Lucide icons or words. |
| Progress ring, seal, or badge for a simple fraction | Decoration around a number | `4/6` and a thin rule. |
| Hover lift on every card | Motion applied to non-interactive surfaces | Hover only on things that can be clicked. |
| Identical vertical padding on every section | No rhythm; the page reads as a stack of blocks | Vary density: a dense list beside an airy statement. |
| Everything visible at once | The model shows all features because they exist, not because they are needed now | Progressive disclosure: one job per screen, details on demand. |
| A modal for every small choice | Heavy interaction for a light decision | Inline disclosure, a select, or a page. |
| No designed empty, loading, or error states | The demo always has data | Design the unhappy paths deliberately. |

### Copy and motion

| Tell | Why it reads generated | Instead |
| --- | --- | --- |
| "Build the future", "Scale without limits", "Your all-in-one platform" | Vague aspiration with no specific noun | Name the user, the object, and the action. |
| "Let's…", "You've got this", "Small steps every day" | Motivational filler that does not help a decision | State the next action and the constraint. |
| "Not just X, but Y" / "It's not about X, it's about Y" | A negative parallelism the model overuses | Say the thing directly. |
| Rule-of-three lists everywhere | A rhythmic default, not a content structure | Use the number of items the content actually has. |
| "Delve", "seamless", "robust", "leverage", "vibrant", "elevate", "unlock" | AI vocabulary; it signals generic marketing | Use the plain verb a teacher would use. |
| Em dash overuse | A known AI writing tell (though not proof) | Use a full stop, a colon, or parentheses. |
| Hedging: "may help", "can potentially", "designed to" | It avoids committing to a claim | Say what it does. |
| Testimonials with no name, photo, or company | Generated social proof | Use a real quote with a real attribution, or none. |
| Fade-and-slide-up on every section | The default entrance; it decorates rather than explains | One orchestrated moment, or none. |
| Hover transitions on everything | Motion without a state change | Motion only for press, open, confirm, or load. |

## The soft-tell budget

Some of these are fine in isolation. The problem is accumulation. Count them per screen:

- pill badge above the H1
- ALL-CAPS eyebrow
- one accent word in the headline
- three equal cards
- tinted icon square before each heading
- stat row
- middle-dot meta string
- arrow on a text link
- decorative divider
- shadow on a static card
- hover lift on a non-interactive card
- monospace for small labels
- a quote card with no real attribution
- a gradient anywhere
- an illustration that does not show the product

**Budget: 2.** At three or more, the screen starts to read as a template.

## False positives

One tell is not proof. A purple gradient can be a deliberate brand choice. An emoji can be the
product. A card grid can be the clearest way to compare plans. The test is not "does it appear on
the list?" but "was it chosen for this brief, or did it arrive by default?" If you keep a tell,
be able to say why in one sentence, and make the rest of the page quieter to compensate.

The goal is not a new uniform. Swapping Inter for Space Grotesk and purple for acid green is not
authorship; it is a different point in the same distribution. Authorship is a coherent set of
choices that comes from the product's subject, audience, and materials.

## Sources

- Anthropic, [Improving frontend design through Skills](https://claude.com/blog/improving-frontend-design-through-skills) (12 Nov 2025): distributional convergence; the "AI slop" aesthetic; typography, theme, motion, background levers.
- Anthropic, [`frontend-design` skill](https://github.com/anthropics/skills/tree/main/skills/frontend-design): the current calibration list of generated-design clichés, including warm cream + terracotta, near-black + acid green, the SaaS card kit, all-caps eyebrows, middle-dot meta strings, and arrows on every link.
- Kosta Canatselis, [Spot the Slop](https://www.mania.design/blog/spot-the-slop-a-ui-designers-guide-to-fixing-ai-defaults/) (23 Jul 2026): typography with no opinion, purple gradients, headlines that could belong to anyone, uniform everything, missing states, motion that is absent or identical, everything visible at once.
- Adrian Krebs, [Design slop](https://www.adriankrebs.ch/blog/design-slop/) and [Developers Digest summary](https://www.developersdigest.tech/blog/ai-design-slop-and-how-to-spot-it) (2026): 1,590-page study, 16-pattern rubric, 22/32/46 split.
- 925Studios, [AI slop web design](https://www.925studios.co/blog/ai-slop-web-design-guide): default typography, decorative color, uniform sizing, missing micro-interactions, content voice.
- Tech Arion, [Why AI websites look the same](https://techarion.com/blog/why-ai-websites-look-the-same-how-to-make-claude-design-better): the nine-lever framework and the 25-point tells audit.
- Wikipedia, [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing): significance puffery, negative parallelism, rule of three, AI vocabulary, hedging, em dash overuse.
- Refactoring UI, [table of contents](https://www.refactoringui.com/): hierarchy, spacing, type, color, depth, fewer borders, empty states.
- Nielsen Norman Group, [Progressive disclosure](https://www.nngroup.com/articles/progressive-disclosure/) and [The aesthetic-usability effect](https://www.nngroup.com/articles/aesthetic-usability-effect/).
