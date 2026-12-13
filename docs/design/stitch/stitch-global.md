# Google Stitch: global prompt and screen coverage

Status: working spec, 9 Dec 2026. Branch: `design/foundation`.
Authority: this file supersedes the Lamp & Leaf palette, the diya, and the Daily
Leaf in `interface-craft`; the seven interface-craft principles still apply.
Scope: the global prompt, the Marigold & Ink system, and the screen matrix for
every surface Stitch will be asked to draw. Per-screen prompts for student and
teacher journeys live beside their journey docs; this file owns the cross-surface
screens and the rules that repeat before every prompt.

Sources: `foundation-brief.md` (chosen direction), `app/public/design/palette-lab.html`,
`app/src/learn.css` (landed tokens), `PRODUCT-BRIEF.md`, `content-model.md`,
`student.md`, `teacher.md`, `mysenpai-ux-audit.md`, and the Duolingo research
(`01-design-system.md`, `05-copy-and-ip-guardrails.md`, `07-decision-log.md`).

---

## 1. Product context

MySenpai is a school product for oral practice. A teacher uploads a textbook
chapter, reviews the six questions, and assigns it to a class. A child opens the
assigned chapter on a phone, taps once, hears a question, answers out loud, and
gets specific feedback on which points landed before the teacher hears it. At the
end the child sees a held summary that marks each question **landed** or
**pending**, and the teacher sees the session. The tone is a school notebook, not
a game: warm paper, near-black ink, one marigold action. There is no score, no
lives, no rank, and nothing is lost by answering badly.

---

## 2. Marigold & Ink

A child's notebook on a warm desk. Cream paper, ink text, marigold for the one
action, jade for progress, brick for recording and error. Familiar Indian
classroom, not a SaaS landing page.

### 2.1 Colour roles

| Role | Hex | Use | Measured contrast |
|---|---|---|---|
| paper | `#F6EFDF` | page background | — |
| paper-deep | `#EFE5D2` | recessed bands, skeletons, pressed paper | ink on it 13.8:1 |
| surface | `#FFFDF7` | cards, sheets, inputs | ink on it 16.9:1 |
| ink | `#1C1B18` | headings, body, primary label | 15.0:1 on paper |
| ink-soft | `#3E3A33` | secondary body, table cells | 9.9:1 on paper |
| muted | `#5E5A50` | meta, captions, helper text | 6.0:1 on paper |
| action | `#F2B134` | primary fill only | ink on it 9.1:1 |
| action-ink | `#1C1B18` | label on the action fill | — |
| action-text | `#7A4E00` | accented text links, button ledge | 6.3:1 on paper |
| progress | `#2F6B4F` | landed points, week strip, completion count | 5.5:1 on paper |
| error | `#B3402E` | errors, recording, pending | 5.0:1 on paper |
| line | `rgba(28,27,24,0.14)` | hairlines, 1px card borders | — |

No other hue. Colour never carries meaning alone: "landed" also says landed.

### 2.2 The action rule: fill, not text

Marigold is a **surface**, never a word. It appears in exactly two places: the
primary button fill, and the lit day in the week strip. Everything else is paper,
ink, and one hairline.

- Small gold text on paper fails contrast, so there is no gold link, no gold
  caption, no gold icon, no gold badge.
- A link is ink with a 2px `action-text` underline (`#7A4E00`). When the accent
  is genuinely needed, the link text is `#7A4E00`, not `#F2B134`.
- Gold never outlines a card, tints a panel, glows, or fills a chip. If a screen
  needs emphasis, it gets a heavier ink heading or more space, not more gold.
- One gold button per view. A second same-weight button is always a quiet button
  or a text link.

### 2.3 Type scale

Two voices: a serif for the tutor, the chapter, and the number; Nunito for
everything you press or scan.

| Role | Size / line | Weight | Family | Use |
|---|---|---|---|---|
| Display | 32/36 mobile, 40/44 desktop | 600 | serif | Login and completion headline, week count |
| H1 | 30/36 mobile, 36/42 desktop | 600 | serif | One per page |
| H2 | 22/28 | 600 | serif | Card and section title |
| Prompt | 28/34 mobile, 34/40 desktop | 600 | serif | The question being recited |
| Body | 16/26 | 400 | Nunito | Reading text, explanations |
| Body small | 14/22 | 400 | Nunito | Helper text, error bodies |
| Control | 15/20 | 700 | Nunito | Button and input labels, sentence case |
| Label | 12.5/18 | 700 | Nunito | Field labels, meta rows |
| Stamp | 10.5/14, 0.14em track | 700 | Nunito, uppercase | One per screen, on a named object only |

Serif stack: `Iowan Old Style`, `Palatino`, `Georgia`, serif.
Body and control stack: `Nunito`, then system UI. No third family, no script, no
condensed display. Numerals are tabular in serif wherever a count is compared
(`4 of 6`, `3 days in a row`).

Stamps survive only on named objects: `TODAY'S RECITATION`, `LANDED`,
`ONE NEXT STEP`. Never an uppercase tracking label above every block.

### 2.4 Spacing, measure, grid

- Scale: 4, 8, 12, 16, 24, 32, 48, 64. Nothing between.
- Page gutter: 20px at 390, 32px at 1440.
- Card padding: 20px mobile, 28px desktop.
- Section gap: 24px mobile, 48px desktop.
- Student measure: one 640px column, centred on 1440. Cards never stretch wider.
- Teacher measure: 240px rail plus one 880px column, max 1140px total.
- Fixed shell: top-level screens open with a 56px sticky brand bar (surface fill,
  1px hairline under, 28px app mark at left, account at right when the page has
  one), then one docked action at the bottom inside the safe area. While
  reciting, the 44px focus app bar replaces it: close, centre label, sound
  toggle, no logo. No page carries two bars.

### 2.5 Radii

| Token | Value | Applies |
|---|---|---|
| card | 20px | cards, sheets, modals |
| control | 13px | buttons, inputs, segmented controls |
| stamp | 2px | stamped labels only |
| pill | 999px | chips, progress circles, and the avatar only; never the mic |

No 24px card, no 8px input, no rounded button at 999px.

### 2.6 Shadows and edges

- Card: `0 2px 0 rgba(28,27,24,0.08), 0 18px 38px -24px rgba(28,27,24,0.45)`.
  One shadow token. Nothing else gets a shadow.
- Primary button: a 3px `#7A4E00` bottom ledge, not a blur. Press moves the
  button down 1px and the ledge to 1px.
- Every other separation is a 1px `line` hairline or 24px of space.
- Page ruling: one 1px rule at `rgba(28,27,24,.055)` every 28px, starting 18px
  from the top, fixed to the viewport, on every screen. It is ink at low alpha,
  never a new hue. One strength everywhere: no grain, no margin rule, no second
  ruling value, no clear masks. At `.02` the rule disappears on real displays,
  which reads as screens having no ruling at all; `.055` is the floor.
- No inner shadows, no glow, no bevel, no glass, no texture image.

### 2.7 Buttons

| Role | Look | Use |
|---|---|---|
| Primary | marigold fill, ink label, 13px radius, 48px tall, 3px ledge | The one action on the screen |
| Quiet | surface fill, 1px line, ink label, 44px tall, no ledge | A real alternative: "See the answers first" |
| Text link | ink text, 2px `#7A4E00` underline | Navigation, "Back", "Sign out" |
| Destructive | quiet button with an `error` label | Delete account only, always behind a confirm |

Sentence case labels, 15–16px/700, verb plus object: "Start: Question 1 of 6",
"Join Class 7B", "Try again". One name per step across the whole flow. No icon
on every button; an arrow only on a primary that leaves the screen. The earlier
uppercase-via-CSS experiment is dropped: caps slowed reading and read as a toy.

### 2.8 Cards

One card per section, one idea per card. Surface fill, 1px line, 20px radius,
card shadow, 20/28 padding. Eyebrow or stamp optional (one, not both), serif
title, one meta line, at most one primary action. No card inside a card, no card
per paragraph, no stat-card row. A list inside a card uses hairlines and
proximity, not a border per row.

### 2.9 Chips and the week strip

- Chip: 999px, 1px border, 12px/700, 5px 10px padding, transparent fill.
  Complete: `progress` text, progress at 40% border. One more pass: `partial`
  text, partial at 40% border. Low coverage: `error` text, error at 40% border.
  Chips label answer points only, never filters or categories.
- Week strip: seven 30px circles, Mon–Sun, 12px/700 letters inside. A lit day is
  jade `#2F6B4F` fill with paper letter; a rest day is a 1px line and muted
  letter. Marigold is never used here: it is the action, not progress.
- StreakMark: one 16px Lucide `Flame` outline, stroke 2, ink `#1C1B18`, beside a
  serif count and `days in a row`. The flame and the strip both count **days**;
  weekends are rest. The flame is never filled, coloured, animated,
  larger than 20px, or alone. At 0 days it is hidden; at 30+ days the count reads
  `30+`. It never appears in the app bar or on L2–L6 while the child is speaking.
  There is no freeze, repair, countdown, or loss copy.

### 2.10 Icons

Lucide outline only, 16px for the streak mark, otherwise 20 or 24px, stroke 2,
`currentColor`, one per row. No filled brand marks, no duotone, no emoji anywhere
including alt text. Identity is a monogram in a paper-deep circle, not a photo.
Decorative icons are removed, not hidden.

### 2.11 Motion

| Token | Timing | Use |
|---|---|---|
| press | 90ms down, 220ms release | buttons, mic |
| card-enter | 340ms `cubic-bezier(.22,1,.36,1)` | screen and card entry |
| stamp | 340ms back-out | `LANDED` |
| swipe | 420ms `cubic-bezier(.22,1,.36,1)` | next card |
| sheet | 300ms out | hint, type, leave, account |
| settle | 300–380ms | completion card only |

No ambient loop, no bounce, no parallax, no confetti. One status-line waveform is
allowed while the mic is live and stops the moment it closes. The mic button
itself does not pulse. Reduced motion
removes the pulse, the card flight, and the settle to a 120ms opacity change,
and keeps every word and action.

### 2.12 The five states

| Control state | Rule |
|---|---|
| rest | as specified above |
| hover | 4% ink overlay, pointer devices only, no lift |
| pressed | 1px down, ledge to 1px |
| focus | 2px ink ring at 2px offset, visible on every control including links |
| disabled | paper-deep fill, muted label, no ledge, and the reason in visible text |

| Screen state | Rule |
|---|---|
| loading | skeleton in the real layout, one status line, 12s timeout then retry |
| empty | what is here, why, one action |
| error | what failed, what survived, one action; never transport text |
| complete | named result, count, one next action |
| offline | one band, the cached content still readable, one retry |

Stress states every screen must survive: 320px width, 200% text, reduced motion,
muted audio, and a slow 3G connection. No horizontal scroll at 320.

### 2.13 Resolved conflicts

| Question | Resolution |
|---|---|
| Diya, Daily Leaf, leaf metaphor | Retired by the product brief. The week strip and the held completion card replace them. |
| Old muted `#5E5A50` on old paper | Was 3.7:1. New paper lifts it to 6.0:1, so 12–14px muted text is legal. |
| Nunito, one family, uppercase controls | Half adopted: Nunito carries body and controls, the serif carries voice, and controls stay sentence case. |
| Gold as tint or border | Removed. Gold is the primary fill only. The lit day is jade. |

### 2.14 Numbered coverage rail

The rail is the chapter's question map. It appears on the question card, the
completion card, the session report, and the teacher's student and session
detail. The circle holds the **question number**; the percentage sits beside the
rail, so no circle carries two numbers.

| State | Circle fill | Number | Meaning |
|---|---|---|---|
| Complete | jade `#2F6B4F` | paper `#FFFDF7` | 100% of required words, in order |
| Partial | mustard `#C98A00` | ink `#1C1B18` | 50–99% |
| Low or none | brick `#B3402E` | paper `#FFFDF7` | 0–49% |
| Current | its coverage fill, plus a 2px jade ring | ink or paper for contrast | the question on screen; paper fill only if unattempted |
| Unasked | paper `#FFFDF7` | ink | 1px `line` hairline, no percentage yet |

- Rail label, one line under the rail: `Question 3 of 6 · 77%` while answering;
  `4 of 6 complete · 72% of words` on a summary.
- Coverage colour is status, never action. Never put mustard, jade, or brick on a
  button. The action stays marigold `#F2B134`.
- Colour is always paired with the number, the percentage, and the status word
  (`Complete`, `One more pass`, `Full pass`). Nothing relies on colour alone.
- More than six questions: the rail scrolls horizontally **inside its card**.
  The page never scrolls sideways.
- The same rail appears at 24px on a question card, 28px on completion, and 32px
  in the report and teacher surfaces.

### 2.15 Grading, in one place

The score is dual and ordered.

```text
required words  = every word except fillers (um, uh, yeah, hmm)
word_score      = matched required words in order / required words
key_score       = covered key points / total key points
coverage        = 0.6 x word_score + 0.4 x key_score
```

- **Exact:** `carbon dioxide` counts; `CO2` does not. No stemming: `current` is
  not `currently`. Only an authored variant list per word may accept a synonym.
- **Ordered:** out-of-order words are ignored and the matched prefix stays. Only
  the next expected word advances. The child continues from the overlap after a
  nudge.
- **Complete** requires 100% of the required words in order. Key points lift a
  partial answer; they never replace the exact words.
- **50–99%** is `One more pass`; **0–49%** is `Full pass`; **100%** is `Complete`.
- The child sees a sentence strip: spoken words jade, remaining words muted with
  a dashed underline, the next two to four words underlined, and one line such
  as `You have 7 of 10 words. Next: "that captures".` No idea chips, no "two of
  three", no score.
- The report and teacher surfaces show the breakdown:
  `Words 7 of 10 · Key points 2 of 3 · 69%`.

### 2.16 The mic control

The mic is one control: an **88px rounded square** (20px radius) with a 34px ink
microphone. It is a button, not a character. One tap starts listening; the same
tap stops the turn. There is no separate stop control.

| State | Control | Label |
|---|---|---|
| Idle | surface fill, 1px line, ink mic, 3px ink ledge at 10% | `Tap to answer` |
| Listening | brick fill, 20px paper stop square, brick label | `Listening` |
| Checking | paper-deep, three ink dots, non-interactive | `Checking your answer…` |
| Mic off | paper-deep, muted mic, 3px brick slash | `Mic off`; `Type instead` stays |
| Error | 2px brick ring, ink mic | `Try again` |
| Disabled | 45% opacity, no ledge | `Waiting` |

- 88px on mobile, 72px in the desktop dock; never below 56px. The whole button is
  the target.
- Press moves the button 2px and drops the ledge to 1px. Reduced motion keeps the
  final state.
- Focus is a 2px ink ring at 4px offset. No shake, no bounce, no pulse.
- The waveform lives in the card status line, never on the button.
- The mic is never marigold. Gold is the action only. The kokeshi is not in the product: Senpai is
 the tutor's voice, and the only mic is this square control.

Reference prototype: `app/public/design/square-mic.html`.

**Senpai is not in the product.** The character has no screen presence for now.
Its design is archived at `app/public/design/senpai-mascot.html` and
`docs/design/research/senpai-mascot-spec.md`; do not place it in a frame.

### 2.17 Streak, ordering, and the class board

- **Streak:** the week card shows the StreakMark, the seven-day strip, `This
  week: N days`, and `My progress`. The flame counts days beside the strip.
  The card is one 44px+ target. No gold on the card.
- **My progress:** a student screen with the streak, words spoken, a
  chapter-equivalent milestone, and three records. No percentile line.
  One gold: `Practise today's chapter`. No rank number, no XP, no badges.
- **Teacher ordering:** inside the existing class roster, a 44px segmented
  control `By need · Most questions · Most words`. No rank column, no podium,
  no medals. The first three rows may be 80px with 20px serif names and a jade
  left edge; rows 4+ stay 56px. The note `Students do not see this list.` sits on
  the control row.
- **Class board:** off by default, teacher-enabled. No podium: an alphabetical
  `Everyone who practised this week` list with 8px jade marks and no counts. No
  bottom, no zeros, no rank number. Footer: `Your teacher chooses whether the
  class sees this board.`
- **Percentile:** not shown to the child. The teacher may see coverage, but no
  rank, percentile, or league. The class board is participation-only and off by
  default.
- **Never:** a full ranked child list, a bottom-of-class, medals, crowns, a
  countdown, a freeze, a repair, or a second gold.

---

## 3. Global prompt block

Paste this before every screen prompt. The screen prompt supplies the screen,
its route, its content, and the states to draw.

```text
You are designing one screen of MySenpai, a school product where a child
practises a textbook chapter out loud and a teacher sees what landed.

Design ONE screen only. Mobile 390 × 844 first. Desktop 1440 × 900 when asked,
same content: student screens keep one 640px column centred, teacher screens
get a 240px rail plus one 880px column. Never invent extra pages.

Style: Marigold & Ink. A child's notebook on a warm desk. Cream paper,
near-black ink, one marigold action, jade for progress, brick for error.
Flat paper, hairline rules, generous space. No gradients, no glass, no blur,
no glow, no decorative blobs or doodles, no 3D, no texture, no emoji. There
is no character and no mascot; the tutor is a voice.

Colour, use only these: paper #F6EFDF, paper-deep #EFE5D2, surface #FFFDF7,
ink #1C1B18, ink-soft #3E3A33, muted #5E5A50, action #F2B134, action-ink
#1C1B18, action-text #7A4E00, progress #2F6B4F, partial #C98A00, error #B3402E,
line rgba(28,27,24,0.14).

Type: Crimson Pro for headings, chapter titles, the question, and numbers
(Iowan Old Style / Palatino / Georgia as the app fallback). Nunito for body,
labels and controls, then system UI. Sentence case everywhere except one
optional stamp. No third family, no novelty display face.

Rules:
- ONE primary action: marigold fill, ink label, 13px radius, 48px tall, 3px
  #7A4E00 ledge. Other actions are a quiet bordered button or an ink text
  link. Never two gold buttons, never two links to the same place.
- Gold is a fill, not text, not a border, not a tint, not a glow. Gold is never
  coverage and never the mic.
- The question rail is numbered. Complete is jade, 50–99% is mustard, 0–49% is
  brick, unasked is paper with a hairline, and the current question keeps a 2px
  jade ring. Show the percentage beside the rail, never inside the circle.
- The mic is one square control: 88px on mobile, 72px in the desktop dock
  (20px/16px radius, 34px/28px glyph). Idle surface, listening brick with a
  20px paper stop square, checking paper-deep with three ink dots, off
  paper-deep with a muted mic and a brick slash, error 2px brick ring, disabled
  45% opacity. No separate stop control, no orb, no mascot. The waveform lives
  in the card status line, never on the button.
- Ordered-word grading is the child-facing truth: spoken words jade, remaining
  words muted and dashed, the next words underlined, one line "You have 7 of 10
  words. Next: "that captures"."
- One paper card per section: surface fill, 1px line, 20px radius, one soft
  shadow. Never a card inside a card.
- 44px minimum targets. 20px gutter. Spacing on 4/8/12/16/24/32/48 only.
- Icons: Lucide outline, 20 or 24px, one per row, never emoji.
- Real copy in Indian classroom English: class, chapter, question, answer,
  landed, pending. No praise, no filler, no exclamation marks, no Lorem
  ipsum, no invented names.
- Show the states that apply: loading, empty, error, disabled, focus,
  offline. An error says what failed, what survived, and the one action.
- Do not copy Duolingo: no green owl, no hearts or lives, no XP or leagues, no
  ranked child leaderboard, no streak freeze, no confetti. The streak flame is a
  16px ink glyph, never a character. The teacher may order the roster; the class
  board is participation-only, alphabetical, and off by default.
- No diya, no lamp, no leaf, no Daily Leaf. The streak is a flame beside a
  seven-day strip, with weekends as rest.
- No dashboard, no pricing table, no chat, no parent portal, no admin
  console, no settings hub, no fake navigation.

Return one screen at the requested size. Do not add sections I did not ask for.
```

---

## 4. Journey to screen matrix

> The canonical, generated-frame checklist is `screen-map.md`. It uses the same
> screen IDs as the per-surface packs (A1, H1, L2, S1, X-01). This matrix keeps
> the older route/component view; where the two disagree, `screen-map.md` wins.

Legend: **documented** = named in a journey doc and reachable in `App.tsx`;
**state** = a state of a documented screen, not a new page; **missing** = needed
by the product docs but absent from the journeys; **later** = explicitly
deferred.

### 4.1 Student

| ID | Screen | Route | Component | Journey | Status |
|---|---|---|---|---|---|
| S-01 | Home, today's one action | `/home` | `StudentHomePage` | S6 | documented |
| S-02 | Read the answers | `/learn/:chapterId` | `LearnPage` | S2 prep | documented |
| S-03 | Recite setup | `/recite/:chapterId` | `RecitePage` | S2 | documented |
| S-04 | One question, live | `/recite/:chapterId` | `RecitePage` | S2 | documented |
| S-05 | Resume mid-session | same | `RecitePage` | S2 | state, missing |
| S-06 | Held completion card | same | `RecitePage` | S3 | documented |
| S-07 | Session report | `/report/session/:id` | `SessionReportPage` | S4 | documented |
| S-08 | Upload a chapter | `/upload` | `UploadPage` | S5 | documented |
| S-09 | Ask a doubt (sheet) | `/recite/:chapterId` | — | — | missing |
| S-10 | My doubts, child-private | — | — | — | missing |
| S-11 | My uploads, personal chapters | — | — | S5 implied | missing |
| S-12 | Streak detail (week strip sheet) | `/home` sheet | — | S6 | state, missing |
| S-13 | Microphone blocked | `/recite/:chapterId` | `RecitePage` | S2 | state, missing |

### 4.2 Teacher

| ID | Screen | Route | Component | Journey | Status |
|---|---|---|---|---|---|
| T-01 | Studio, classes | `/teacher` | `TeacherStudioPage` | T1, T2 | documented |
| T-02 | One class | `/teacher/classes/:id` | `TeacherClassPage` | T2, T3 | documented |
| T-03 | Invite sheet | same | `TeacherClassPage` | T3 | documented |
| T-04 | Upload a chapter | `/teacher/upload` | `UploadPage` | T4 | documented |
| T-05 | Chapter review and assign | `/teacher/chapters/:id` | `TeacherChapterPage` | T4 | documented |
| T-06 | One student | `/teacher/students/:id` | `TeacherStudentPage` | T5 | documented |
| T-07 | One session | `/teacher/sessions/:id` | `TeacherSessionPage` | T6 | documented |
| T-08 | Class progress: aggregate and follow-up | — | — | T1 implied | missing, required by D5 |
| T-09 | Doubt board, filter by chapter | — | — | — | missing |
| T-10 | Create a subject | — | — | — | missing |
| T-11 | Assign a chapter | class page section | — | T2/T4 | thin, name it |
| T-12 | No classes yet | `/teacher` | — | T1 open | state, missing |

### 4.3 Cross-surface

| ID | Screen | Route | Component | Journey | Status |
|---|---|---|---|---|---|
| X-01 | Sign in | `/login` | `LoginPage` | S1 | spec below |
| X-02 | Create account | `/signup` | `SignupPage` | S1 | spec below |
| X-03 | Join with a code or token | `/join`, `/join/:token` | `JoinPage` | S1 | spec below |
| X-04 | Join, expired code | `/join/:token` | `JoinPage` | S1 | spec below |
| X-05 | Account and settings | account popover | `AppChrome` | — | missing from journeys, spec below |
| X-06 | Page not found | any | — | — | spec below |
| X-07 | Offline | any | — | — | spec below |
| X-08 | Loading | any | — | — | spec below |
| X-09 | Generic error | any | — | — | spec below |
| X-10 | Install app | popover + sign-in row | `InstallApp` | — | exists; spec below, no standalone frame |
| X-11 | Text-only session (browser providers) | state of L2/L5 | `RecitePage` | — | exists; spec below, no new frame |

### 4.4 Missing, and where it belongs

| Gap | Why it is missing hurts | Proposed home |
|---|---|---|
| Doubt capture and doubt list | The brief makes doubts child-private and teacher-visible; no journey owns them | A sheet in S-04, a list under S-01 |
| Doubt board | Teachers cannot pin an anonymised explanation | Teacher class page, T-09 |
| Class progress | D5 requires aggregate plus a follow-up queue, not a full ranked list | Teacher studio, T-08 |
| My uploads | A student upload is personal practice; there is nowhere to return to it | Student home secondary section |
| Subject creation | The content model allows it in the pilot | Inside teacher upload, T-04 |
| Resume and mic-blocked states | The audit found both broken; neither is a designed state | `RecitePage` states |
| Streak detail sheet | The week strip needs one place to explain "3 days in a row" | Home sheet, S-12 |
| Teacher first run | T1 leaves the no-class screen open | `/teacher` empty state |

### 4.5 Explicitly later

| Surface | Source of the deferral |
|---|---|
| Admin console | `content-model.md`: admin is an operator script in the pilot; role and UI later |
| Chat | `PRODUCT-BRIEF.md`: no free chat channel; doubts are structured |
| Payments, pricing, school billing | Payer comes later; D3 rejects any purchase surface in a child's route |
| Parent dashboard | Parent is not a user in the pilot |
| Ranked child leaderboard | Rejected. The teacher may order the roster; the class board is an opt-in participation list, alphabetical, no full rank and no bottom (§2.17). |
| XP, avatars, seals | D2: XP internal now, avatars deferred |
| Notification digest | Open question 28; not designed yet |
| Poem line and stanza editing | `content-model.md`: a later addition |

Coverage: 48 unique canvas screens (95 frames); 11 student or teacher
surfaces still unowned, 4 of them states; 11 cross-surface rows, X-10 and X-11
specified below as states; 8 deferred surfaces.

---

## 5. Cross-surface specs

Desktop is the same screen: the card keeps its mobile width (420–640px,
depending on the screen) and centres in the frame, and the paper fills the
rest. No new column, no second panel, no footer. Exceptions (D24, 13 Dec 2026): at ≥1024px sign-in
and create-account use the left story panel beside the 380px form column (X-01/X-02), and the recite
setup face spans the full 1120px container with a start-card row; student home canonical route is
`/home` (`/` redirects students there; teacher `/` → `/teacher` unchanged).

### X-01 Sign in

Job: return to the one assigned chapter. One action: sign in.
Mobile: app mark 28px top left, 48px below a serif H1 "Sign in", one line "Say
the chapter out loud.", a paper card with Email and Password, the marigold
button "Sign in", and one text link "New here? Create an account". Nothing else.
States: empty fields with no pre-filled demo values; field error; wrong password
"Those details do not match. Check the password."; network "Could not reach
MySenpai. Your details are still here. Try again."; loading "Signing in…".

```text
Screen: Sign in, mobile 390x844 then desktop 1440x900.
Top to bottom: 28px app mark, serif heading "Sign in", one line "Say the
chapter out loud.", a single paper card with two fields (Email, Password)
and the marigold button "Sign in", then one ink text link "New here? Create
an account". Nothing else on the page.
Show the empty state: both fields empty, focus ring on Email.
No install prompt, no demo account rows, no second card, no testimonial.
```

### X-02 Create account

Job: get a name, an email, and a role. One action: create the account.
Mobile: back link, H1 "Create your account", one line "Your class code can be
added later." Card: Name, Email, Password with "At least 8 characters", a
two-option segmented control "Student / Teacher" with Student selected, marigold
"Create account". Text link "I already have an account."
States: field errors under their fields; duplicate email "This email already has
an account. Sign in instead."; submitting "Creating your account…".

```text
Screen: Create account, mobile 390x844.
Back link top left, serif heading "Create your account", one line "Your
class code can be added later." One paper card: Name, Email, Password with
helper "At least 8 characters.", then a two-option segmented control
"Student / Teacher" with Student selected, then the marigold button "Create
account". Under the card one text link "I already have an account."
No avatar picker, no plan choice, no school logo upload, no pricing.
```

### X-03 Join with a code or token

Job: put the child in their own class. One action: join this class.
Mobile: H1 "Join your class", one card with a single "Class code" field and the
helper "Your teacher gives you this code.", marigold "Join this class", quiet
link "Back to sign in". Token version: same card, serif title "Class 7B",
meta "Science · Class 7 · Ms Rao", button "Join Class 7B", and the code field
still visible below.
States: empty; joining; unknown code "No class uses that code. Check it with your
teacher."; already joined "You are already in Class 7B. Open home."

```text
Screen: Join a class, mobile 390x844. Auth screen, no app navigation.
Serif heading "Join your class". One paper card: a single field "Class
code" (large, uppercase, 6-8 characters), helper "Your teacher gives you
this code.", marigold button "Join this class". Below the card one quiet
link "Back to sign in".
No chapter list, no library fallback, no marketing block.
```

### X-04 Join, expired code

Job: recover from a dead invite without leaving the page. One action: try the
new code.
Mobile: same shell as X-03. Card begins with the error line "This code has
expired." in `error`, body "Enter the code your teacher gave you, or ask for a
new one." The code field is always present, pre-filled with the old code and
selected. Button "Try this code". No dead end, no second error page.

```text
Screen: Join a class, expired invite, mobile 390x844. Same layout as the join
screen. Inside the card, above the field: "This code has expired." in brick
red, then one line "Enter the code your teacher gave you, or ask for a new
one." The class code field is visible, pre-filled and selected. Marigold
button "Try this code". Quiet link "Back to sign in".
No illustration, no support email, no separate error page.
```

### X-05 Account and settings

Job: check identity, fix the microphone, sign out. No primary action.
Mobile: H1 "Your account", a definition list (Name, Role, Class, Email), then two
state rows: "Microphone — Allowed" or "Blocked" with "Change it in your browser
settings."; "Install app — Add MySenpai to your home screen." Last: quiet "Sign
out", then a text link in `error` "Delete my account" behind a confirm sheet:
"Delete your account? Reports and recordings are removed. Your teacher keeps the
class record."
No avatar upload, no theme switch, no subscription row, no settings hub.

```text
Screen: Account, mobile 390x844. A plain paper page, not a dashboard.
Serif heading "Your account". A definition list: Name, Role, Class, Email.
Then two rows with a hairline between: "Microphone" with the state "Allowed"
or "Blocked" and one helper line; "Install app" with "Add MySenpai to your
home screen." At the bottom a quiet button "Sign out", and below it one text
link in brick red "Delete my account".
No primary marigold button on this page. No avatar, no cards in cards.
```

### X-06 Page not found

Job: send the person back to the one next action. One action: go home.
Mobile: centred card, max 420px, serif H1 "This page does not exist.", one line
"The link may be old, or the chapter was removed.", marigold "Go to my home"
(teacher: "Go to your classes"), quiet link "Back".

```text
Screen: Page not found, mobile 390x844.
One centred paper card, max 420px wide: serif heading "This page does not
exist.", one line "The link may be old, or the chapter was removed.", the
marigold button "Go to my home", and one quiet link "Back".
No illustration, no search field, no sitemap, no suggested chapters.
```

### X-07 Offline

Job: keep the last chapter readable. One action: read the last chapter.
Mobile: a quiet `paper-deep` band at the top of the current screen: "You are
offline." and "Your last chapter is still readable. Reciting needs a connection."
Below it, the cached chapter card stays readable with one primary "Read the last
chapter" and a text link "Try again". Not a full-page takeover.

```text
Screen: Offline, mobile 390x844. Keep the page the child was on.
A full-width band in paper-deep at the top: "You are offline." plus one line
"Your last chapter is still readable. Reciting needs a connection." Below
the band, the last chapter card, fully readable, with the marigold button
"Read the last chapter" and one text link "Try again".
No wifi illustration, no countdown, no blocking modal.
```

### X-08 Loading

Job: hold the layout, not the attention. One status line.
Mobile: skeleton in the real layout — greeting bar, one card rectangle, one
button rectangle, all `paper-deep` at 20px radius, no shimmer. One 14px muted
line with `role="status"`: "Opening your chapter…". At 12 seconds replace it with
"This is taking longer. Check your connection." and show "Try again".

```text
Screen: Loading state for home and for a chapter, mobile 390x844.
Draw the real layout as paper-deep skeleton blocks: a greeting line, one
card 20px radius, one button 48px tall. No spinner, no shimmer, no logo
splash, no bouncing dots. One small muted line under the card: "Opening
your chapter…".
```

### X-09 Generic error

Job: keep the work, offer one retry. One action: try again.
Mobile: card max 480px, serif H1 "Could not load this page.", one line "Nothing
was lost. Your last saved answer is still there.", marigold "Try again", text
link "Go to my home". No error code, no transport text, no apology paragraph.

```text
Screen: Error state, mobile 390x844.
One paper card, max 480px: serif heading "Could not load this page.", one
line "Nothing was lost. Your last saved answer is still there.", the
marigold button "Try again", and one text link "Go to my home".
No error code, no stack text, no illustration, no long apology.
```

### X-10 Install app — spec added 13 Dec 2026

The app shipped PWA install before the design had a frame for it. This text is the spec; there is
deliberately **no standalone install screen** — install lives inside A1 (sign-in, a quiet row under
the form) and X-05 (the `Install app` state row).

Job: add MySenpai to the home screen when the person asks, never nag. States, in order:
- Available (browser offers install): tapping the row fires the native install prompt. Nothing
  custom drawn over the OS sheet.
- iOS/topics without a prompt: the row expands to one instruction line, `Tap Share, then
  "Add to Home Screen".`
- Installed: the row is hidden everywhere.
- Dismissed: the row hides for 30 days, then returns once.
- In-app browsers (webviews that cannot install): the row never shows.

No banner, no modal takeover, no first-visit prompt, no rating or notification ask attached to it.
The service worker behind it (shell network-first, assets cache-first, `/api` and `/ws` never
cached) is invisible; there is no "update available" prompt — new versions take over on the next
natural load.

```text
Screen: Install row states, mobile 390x844.
A plain paper page showing two rows separated by a hairline, as they appear inside the account
page: "Install app" with the sub-line "Add MySenpai to your home screen."; below it, expanded,
"Install app" with the sub-line "Tap Share, then Add to Home Screen." No button, no marigold,
no illustration, no banner.
```

### X-11 Text-only session (browser providers) — spec added 13 Dec 2026

When no server voice is configured, the same live session runs text-only inside the same socket:
L2/L5/L6 screens unchanged, answers typed (L5) or sent by the browser's own speech recognition,
tutor lines arriving as text and spoken with the browser voice where available. This is a **state
of the recite screens, not a new screen** — no frame, no provider names anywhere on screen, and
provider failures are absorbed server-side (the session continues; there is no provider-error
surface). The sound toggle still mutes only the feedback chimes (D7). The grading, coaching,
reveal, and read-back machinery runs identically; only the audio transport differs.

---

## 6. How to use with Stitch

1. **One screen per prompt.** Never "design the app". Paste the global block,
   then one screen, then stop. If the output includes extra sections, delete the
   extras in the prompt and regenerate.
2. **Mobile first.** Ask for 390 × 844 and get it right before 1440 × 900. The
   phone is the real product; desktop is the same content in a wider frame.
3. **One state at a time.** Generate the resting screen, then a second
   generation for empty, then error, then loading or offline. Do not describe
   four states in one prompt; Stitch averages them into none.
4. **Name the strings.** Real chapter, real question, real button label. Stitch
   fills unlabeled space with plausible filler, and filler is the tell.
5. **Change one thing.** Re-prompt for a single difference — one radius, one
   heading size, one action. Chat-patching many changes drifts the layout.
6. **Treat output as a sketch.** Redraw in the repo's CSS. Never paste Stitch
   markup, class names, or generated SVG into `app/`.
7. **Keep a reject pile.** If a generation needs two gold buttons to work, the
   screen is wrong, not the prompt.

Review checklist, run on every generated screen:

| Check | Pass condition |
|---|---|
| Squint | One focal point: the primary action. Nothing else competes. |
| Grayscale | Hierarchy survives with no colour; the action is still the loudest object. |
| Swap logo | Replace the app mark with another ed-tech logo. If it still fits, the screen is generic. |
| Five seconds | A stranger can name the one action without reading the body. |
| Read aloud | Copy sounds like a teacher, not a brochure: no praise, no filler, no "let's". |
| 320px | No horizontal scroll, no clipped label, docked action clears the safe area. |
| Keyboard | Tab reaches every control, focus ring is visible at 3px, Enter does not fire behind a sheet. |
| Slow connection | Skeleton, one status line, 12s timeout, one retry. No spinner alone. |

---

## 7. Do and don't for Stitch

| Do | Don't |
|---|---|
| Use one paper card and one marigold action per screen | Generate a dashboard, a stat-card row, or a settings hub |
| Name the chapter, the question, and the count | Generate a pricing page, plan comparison, or upgrade banner |
| Keep the palette roles and one shadow | Generate a chat app, message thread, or inbox |
| Write real Indian classroom copy | Generate a full ranked child list, a bottom-of-class, medals, or a rank number. A participation list is allowed (§2.17); no podium. |
| Start mobile at 390 × 844 | Generate hearts, lives, XP badges, leagues, or streak freezes |
| Give each state its own generation | Copy Duolingo's green owl, its flame character, confetti, or button slab. Senpai is the tutor's voice; there is no character. |
| Keep 44px targets and a visible focus ring | Use emoji, gradients, glass, blur, glow, decorative blobs, or doodles |
| Show the week strip as information | Add a diya, lamp, leaf, or a Daily Leaf masthead |
| Use serif for voice and Nunito for controls | Use a novelty display face, all-caps sentences, or tracked eyebrows |
| Leave space when unsure | Add a second gold button, a badge, or a "just in case" panel |
