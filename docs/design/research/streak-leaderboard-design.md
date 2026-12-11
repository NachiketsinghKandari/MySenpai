# Streak, leaderboard, and milestone design

Status: design proposal, 9 Dec 2026. Branch `design/foundation`.
Scope: the visible streak flame, the teacher's class ordering, the optional class board, and the
percentile / chapter-equivalent moments. Mobile 390×844 first; 1440 is the same content wider.
Not code, not a route change. No Stitch output was produced.

Authority: `stitch-global.md` (tokens, coverage rail, mic, states) and `interface-craft` are the
contract. This file only proposes the three additions and names where each one lives.

---

## 0. What this reopens

Three canonical decisions are being asked to move. Each is a separate accept/reject, so a reviewer
can take one and leave the others.

| Existing decision | Where it is written | What this proposal does |
|---|---|---|
| "There is no flame, no diya, no leaf. The week strip is the streak object." | `stitch-global.md` §2.9, `foundation-brief.md` | Adds a **16px ink `Flame` glyph** to the week card. No colour, no fill, no animation, no mascot. The strip stays the streak's body; the flame is one word of emphasis beside the count. |
| "No leaderboard" | `stitch-global.md` §3 (global prompt), §4.5, D5 | Keeps the **student** leaderboard out. The ranked view is teacher-only, inside the existing class roster. |
| "Teacher-only progress, not a podium" | D5 | Unchanged for ranking. A teacher-gated **participation board** is offered as the class-visible option, default off, no order and no counts. |
| Streak unit is the week, weekends rest | `stitch-global.md` §2.9 | Unchanged, and now explicit: **flame counts weeks, strip counts days.** Nothing counts days across weeks. |
| No XP, badges, seals | D2 | Unchanged. Milestones are **records with dates**, not badges. |

If the first row is rejected, everything else here still works: the week card, the teacher ordering,
the milestones, and the percentile all survive without the glyph. That is the fallback in §2.6.

---

## 1. The streak

### 1.1 The model, in one line

> Flame = consecutive **weeks** with at least one answered question. Strip = this week's **days**.
> Saturday and Sunday are rest.

This is already the product's model (`3 weeks in a row`); the flame does not change it. The reason
to keep the week as the unit is a school reason, not an aesthetic one:

- A child may share a phone, travel for a wedding, sit an exam, or be ill. A daily streak with a
  "lost" state punishes all four, and the punishment lands hardest on the child with the least
  reliable device.
- A weekly floor is enough to build a habit and weak enough to be recoverable.
- "This week: 3 days" already gives the daily texture. Nothing is lost by not counting days across
  weeks.

Daily streaks, streak freezes, streak repair, and a midnight countdown are all **out**. The streak
can end. When it ends the flame disappears and the app says nothing about it; the best streak stays
on `My progress` as a record.

### 1.2 Is a flame acceptable? — yes, with seven rules

A flame is acceptable **as a glyph**, not as a character. The difference is the whole answer.

| Property | Decision |
|---|---|
| Icon | Lucide `Flame`, outline only, 16px (20px on `My progress`), stroke 2 |
| Colour | `currentColor` = ink `#1C1B18`. No other colour, ever |
| Fill | Never. No filled flame, no duotone, no inner flame |
| Motion | None. No flicker, no pulse, no glow, no loop |
| Size | 16 or 20px. Never larger than the count, never an illustration |
| Alone? | Never. It always sits beside a number and the words `weeks in a row` |
| Placement | Inside the week card, and in the `My progress` header. Nowhere else |

**Why ink and not a warm colour.** The four candidates all fail:

- **Gold `#F2B134`** — gold is the one action. A flame on the same screen as the gold button is a
  second gold object, and small gold on paper is ~1.7:1, effectively invisible.
- **Mustard `#C98A00`** — measures 2.58:1 on paper. Fails the 3:1 minimum for a graphical object, and
  mustard already means 50–99% coverage.
- **Brick `#B3402E`** — passes contrast but brick means recording and error. A red flame reads as
  alarm, which is the Duolingo feeling we are removing.
- **Jade `#2F6B4F`** — passes contrast, but green fire is a lie, and jade is already the coverage
  and completion colour. Two meanings on one hue.

Ink is the only colour that adds no meaning and survives grayscale, 320px, and 200% text. The flame
then reads as a **mark on a page**, like a teacher's tick, not as a pet.

### 1.3 How this avoids Duolingo's flame coding

Duolingo's flame is a *character*: orange, illustrated, eyed, animated, with a name, a freeze, a
repair, and a push notification that says you will lose it. Remove all six and the shape is just a
shape. The seven rules:

1. **No character.** No face, no eyes, no name, no voice, no personality. It is a 16px stroke.
2. **No warm fill.** Ink only. The brand's warmth comes from paper, not from the icon.
3. **No ambient animation.** Nothing flickers. Reduced motion has nothing to remove.
4. **No loss framing.** Never "You will lose your 4-week streak", never a countdown, never a
   reminder that mentions the streak.
5. **No purchase or repair.** No freeze, no gems, no restore. A missed week resets to zero silently.
6. **Never the hero.** The flame is never the largest object, never a headline, never a badge on the
   app icon, and never on the recitation card while the child is speaking.
7. **Cap the display.** At 30 weeks show `30+` rather than an ever-growing identity number.

### 1.4 Fallback ladder

If review says the flame still reads as Duolingo, step down in this order. Each step keeps the
feature.

1. Flame, ink, 16px. *(proposed)*
2. **No glyph.** A serif `4` and `weeks in a row` is already a streak. Delete the icon, keep the
   count, keep the strip. This is the quietest correct version and costs nothing.
3. A 2px-radius stamp `4 WEEKS`. Allowed by §2.3, but louder than option 2 for no extra meaning.

Do not replace it with a sun, a spark, a lightning bolt, or a star. Those are worse: they either
mean AI, energy, or a reward.

---

## 2. Component specs

### 2.1 `StreakMark` — the flame and the count

```
[Flame 16]  4  weeks in a row
```

| Property | Mobile (390) | `My progress` |
|---|---|---|
| Glyph | 16px, stroke 2, ink | 20px, stroke 2, ink |
| Count | serif 20/24, 600, `tabular-nums` | serif 32/36, 600, `tabular-nums` |
| Unit label | Nunito 13/18, 700, ink-soft | Nunito 15/20, 700, ink-soft |
| Gaps | 8px glyph → count, 6px count → label | 10 / 8 |
| Container | none | none |
| Alignment | one baseline, left-aligned with the card's left edge | same |
| Target | the whole week card is one 44px+ target that opens the streak sheet | n/a |

**States**

| State | What renders |
|---|---|
| 0 weeks | Nothing. No flame, no `0`. The card shows the empty line instead |
| 1 week | Flame + `1 week in a row` |
| 2–29 weeks | Flame + the number + `weeks in a row` |
| 30+ | Flame + `30+` + `weeks in a row` |
| Reset (missed a week) | Nothing. Same as 0. `My progress` keeps `Longest streak` |
| Loading | 16px paper-deep square where the flame sits, 48px bar where the count sits |
| 320px | Glyph 16, count 18, label wraps under the count. Nothing clips |
| 200% text | Count 20 → 24, label wraps to two lines, glyph stays 16 and stays on the first line |
| Reduced motion | No change; there is no motion to reduce |

**Never:** gold, filled, animated, above 20px, in the greeting row, in the app bar, on L2–L6, or on
E1.

### 2.2 The week card (the streak card)

The card already exists on H1, H2, and L7. Three additions, no new card and no new section.

```
┌────────────────────────────────────┐
│ [Flame] 4  weeks in a row          │   ← StreakMark, one line
│                                     │
│  M   T   W   T   F   S   S          │   ← seven 30px circles, unchanged
│  ●   ●   ●   ○   ○   ·   ·          │
│                                     │
│  This week: 3 days                  │   ← 13 muted
│  Saturday and Sunday are rest days. │   ← 12 muted
│                                     │
│  My progress                  →     │   ← text link, 44px
└────────────────────────────────────┘
```

| Property | Value |
|---|---|
| Container | surface `#FFFDF7`, 1px line, 20px radius, 20px padding, one card shadow |
| Type | `StreakMark`, then the strip, then `This week: 3 days` at 13/18 muted |
| Rest line | 12/18 muted. Kept: it is the rule that makes a rest week fair, not filler |
| Action | one text link `My progress`. No gold. The card is also tappable as a whole |
| Copy at 0 | No flame. `This week: 0 days` then `One answer lights this week.` |
| Nets | The week query is not shipped (`student-screens.md` §Data honesty). Until it is, show the circles and hide the flame and the number. Never seed a number |

### 2.3 `LeaderboardRow` — teacher only

No podium, no rank column, no medal, no percentage. **Order is the ranking; the number is the
metric.** Removing the position column removes the thing a child could be shown, screenshotted, or
projected.

**Desktop (≥1024), inside the roster table**

| Column | Width | Align | Type |
|---|---|---|---|
| Name | 1fr, min 180 | left | Nunito 16/24, 600, ink |
| Questions | 88px | right | serif 16, tabular, ink |
| Words | 72px | right | serif 16, tabular, ink-soft |
| Last recitation | 104px | right | Nunito 13/18, muted |

Row 56px, 1px hairline bottom, no zebra, no card per row, no hover lift.

**Mobile (390), two lines, 64px**

```
Meera                               Today
18 of 24 questions · 412 words
```

**Rules**

- Children with no activity in the window sit at the end under the quiet label `Not started`. They
  show no zeros and no dash; the row is muted and keeps their name.
- Ties: equal value → alphabetical by first name. No joint-position notation. If a printed board
  ever needs positions, use competition ranking (1, 2, 2, 4), never "joint 2nd".
- No avatar, no photo, no roll number, no student ID, no class percentage, no delta arrow.
- Sorting is a 44px segmented control at 13px radius, selected = ink fill with paper label:
  `By need` (default) · `Most questions` · `Most words`.
- The teacher note sits on the same row as the control, 12px muted: `Students do not see this list.`

### 2.4 `ParticipationRow` — the class board, if the school asks

```
Aarav                                ●
Ananya
Ishan                                ●
Meera                                ●
```

| Property | Value |
|---|---|
| Height | 44px minimum, hairline between |
| Name | Nunito 16, ink |
| Mark | 8px jade `#2F6B4F` circle in a fixed 24px right column, `aria-label="Practised this week"` |
| No mark | nothing. No dash, no zero, no grey dot |
| Order | alphabetical, always. This is the one board where order carries no meaning |
| Counts | none. Another child's numbers are never shown to a child |
| Legend | `A green mark means one or more questions this week.` at 13px muted, once, under the title |

This is a wall chart, not a league. There is no bottom to be at, because there is no top.

### 2.5 `MilestoneCard`

```
┌────────────────────────────────────┐
│ This week                          │   ← 13 muted
│                                    │
│ 1,240                              │   ← serif 32, tabular
│ words spoken                       │   ← 16 ink
│                                    │
│ That is five times the words in    │   ← 15 ink-soft
│ "Nutrition in plants".             │
│                                    │
│ My progress                  →     │   ← text link, 44px
└────────────────────────────────────┘
```

| Level | Element | Spec |
|---|---|---|
| 1 | Number | serif 32/36, 600, tabular, ink. The only loud thing in the card |
| 2 | Unit | Nunito 16/24, ink, directly under the number, no gap larger than 4px |
| 3 | Chapter line | Nunito 15/23, ink-soft, max three lines at 390 |
| 4 | Label | Nunito 13/18, muted, above the number, sentence case, no stamp |
| 5 | Action | one text link, ink with the `#7A4E00` underline at 2px. **No gold** |

**Rules.** No count-up animation, no ring, no icon, no badge, no "new" flag. The card is static on
first frame under reduced motion and under normal motion alike. It appears on `My progress` only;
on H1 the same content is a **13px line inside the week card**, not a second card, so home keeps one
card per section.

**States.** Loading: paper-deep bars at 32/16/15 heights. Empty: `No words counted yet this week.`
plus `Start with one question.` Error: one line, `Your words did not load.` and a quiet `Try again`;
a passive card never gets the screen's gold. 320: number 28, chapter line wraps to four. 200% text:
number 32 → 36, card grows, nothing clips.

### 2.6 `PercentileLine`

One line. Not a chip, not a badge, not a bar, not a colour.

| Surface | Style | Copy |
|---|---|---|
| `My progress` | Nunito 15/23, ink-soft, under the chapter line | `You are in the top 10% of Class 7B for questions completed this week.` |
| S4 class summary | part of the 13px muted class line | `21 of 28 practised · 1,840 words this week` |
| S9 student detail | Nunito 13/18, muted, inside the progress card | `Top 10% of Class 7B for questions completed this week.` + `Meera does not see this line.` |

**Gating.** The line renders only when all four hold:

1. **n ≥ 15** children in the class had activity in the window. Below that, comparisons are noise.
2. The child is in the **top half**. The bottom half never gets a comparative line; it gets the
   personal delta instead (§7.2).
3. The band is rounded: `top 10%`, `top 25%`, `top half`. Never `top 13.4%`.
4. The metric and the period are named in the sentence. A percentage with no noun is not a fact.

**Why the metric is questions, not words.** A words percentile is a volume contest: it rewards the
fast, the loud, and the child with a phone at home, and it penalises a stammer or a quiet voice.
Questions completed is the thing the product exists to move, and it cannot be inflated by repeating
one answer, because each question counts once per week. Words still carry the *pride* moment
(chapter-equivalent), where there is no comparison and therefore no loser.

**Never** on H1, H2, L7, or E1. The recitation surfaces carry the child's own evidence only; a
comparative line there would compete with the one thing the screen is for.

---

## 3. Screen placements

Two new screens, well under the three-screen budget. Everything else is a section on a screen that
already exists.

| Screen | What it gets | Why here |
|---|---|---|
| **H1** home, assigned | Week card gains `StreakMark` and the text link `My progress`. One 13px milestone line appears inside the card when a whole chapter-equivalent is crossed | The strip is already the streak; the flame belongs beside it. No new card, no new gold |
| **H2** home, no assignment | Same week card. Flame shows only if the child has a streak from uploads or an earlier class | A streak is activity, not assignment. At 0, no flame |
| **L7** completion | `StreakMark` inside the existing week card. One 13px line under the card when a milestone is crossed. No link | The completion card is the one place a number is allowed to be warm. Still no confetti, no flash, no sound |
| **E1** report | **Nothing.** No flame, no percentile, no milestone, no board | The report is evidence. A reward line competes with the diagnosis and would be the only thing a child reads |
| **S4** class detail | Roster gains the 44px sort control (`By need` / `Most questions` / `Most words`), the class line `21 of 28 practised · 1,840 words this week`, and the note `Students do not see this list.` | One roster, three orders. A second list of the same 28 children is the mistake to avoid |
| **S9** student detail | One `PercentileLine` inside the progress card, 13px muted, plus `Meera does not see this line.` | The teacher's job is to notice, not to announce |
| **S10** session detail | **Nothing.** The existing `Words 34 of 48` already feeds the metric | A session is not a contest |
| **S-12** streak sheet (exists) | Becomes the flame's tap target: title `Your streak`, the rule in one line, four mini week strips, `Best: 6 weeks`, text link `My progress`. No gold | The sheet already exists for "3 weeks in a row". Do not add a screen |
| **`/progress`** *new* | Streak, this week's words, chapter-equivalent, percentile, three records, one gold | The one place a child sees their own numbers and no one else's |
| **`/class`** *new, optional* | Alphabetical participation board, teacher-gated, default off | The only class-visible surface, and it ranks nobody |

### 3.1 New screen A — `/progress` "My progress"

```
Back  Home
My progress
Aryan · Class 7B

[Flame] 4  weeks in a row
M T W T F S S
This week: 3 days
Saturday and Sunday are rest days.

This week
1,240
words spoken
That is five times the words in
"Nutrition in plants".
You are in the top 10% of Class 7B
for questions completed this week.

Records
Longest streak        6 weeks · Nov 18
Best week             1,240 words · this week
Most in one session   312 words · 4 Dec

[ Continue: Question 3 of 6 ]
```

Four blocks, one gold, no charts, no rings, no badge grid. If the child has no open chapter the gold
becomes `Practise your own chapter`; with no class, `Join a class` (same rule as H2). Back link
`Home`. Records are three rows of text with a serif number and a muted date — a record, not a trophy.

**One gold.** No second button. If a teacher wants to see the same numbers they use S9, not this
screen.

### 3.2 New screen B — `/class` "Class board" (optional, ship only if a teacher asks)

```
Back  Home
Class 7B this week
A green mark means one or more questions this week.

Aarav                          ●
Ananya
Ishan                          ●
Meera                          ●
…
```

No counts, no order, no rank, no names hidden by absence. Reached from one quiet row on H1 below the
fold, shown only when the teacher has turned the board on. If it is off, the row is not there and
the route returns to `/` with `Your teacher has not shared the class board.`

---

## 4. Metrics, so this is buildable

Window: Monday 00:00 to Sunday 23:59, Asia/Kolkata. All numbers are per class.

| Metric | Definition | Anti-gaming |
|---|---|---|
| **Questions completed** | Distinct `(chapter_id, question_index)` whose best coverage in the window is 100% with required words in order | Counts once per question per week, however many attempts. Repeating one answer cannot move it |
| **Words spoken** | Transcript words the child actually said, summed over distinct `(chapter_id, question_index)` per day, using the best attempt of that day | Cap at 2× the question's required-word count per day. Prevents rambling from inflating the number, and still credits a child whose words did not match |
| **Chapter-equivalent** | `floor(week_words / required_words_of_chapter)`, chapter = the child's most recent recited chapter | Shown at ≥2 only. Below 2 there is no line |
| **Percentile band** | Rank of the child's questions-completed among classmates with ≥1 activity, expressed as `top 10%` / `top 25%` / `top half` | n ≥ 15, top half only, bands only |

Data honesty stays as written in `student-screens.md`: a number with no source is not shown. Until
the streak query and the words query ship, the flame and the numbers are hidden, not seeded.

---

## 5. Leaderboard safety

### 5.1 What a child sees

- Their own numbers on `My progress`, and nobody else's.
- If the teacher enables the class board: names, alphabetical, with a jade mark for `practised this
  week`. No counts, no order, no positions, no percentages, no "top".
- Never: a rank, a bottom, a "last", a class average, another child's words, another child's streak,
  or a comparison between classes.

### 5.2 What only the teacher sees

- The ordered roster: name, questions completed, words spoken, last recitation.
- The not-started group.
- The per-child percentile line on S9.
- The class summary line on S4.

### 5.3 Avoiding shame at the bottom

1. **No rank numbers.** Order is the ranking. A list with no positions cannot be read aloud as
   "you are 28th".
2. **No zeros.** A child with no activity shows `Not started` in muted ink, never `0 questions`,
   never a dash, never red.
3. **Red is never a position.** Brick stays reserved for recording and errors. No coverage colour,
   mustard or brick, ever appears on a leaderboard row.
4. **No bottom-N view.** There is no "who needs help" sort by lowest. The existing `By need` sort is
   about a specific stuck question, not about volume, and it is a teacher's working list, not a
   ranking.
5. **No projection mode.** No present button, no full-screen board, no autoplay. If a teacher
   projects the roster, that is their choice, but the product does not make it a feature.
6. **No notification about position.** Nothing pushes "you moved up" or "you dropped".
7. **Words never rank children.** Words are the private pride metric; questions are the comparison.
8. **Opt-out is per child.** In S9, `Keep this child off the class board`, helper `The name is
   removed for everyone, not blanked.` A blank row is worse than no row.

### 5.4 Ties

- No rank column, so ties are just adjacent rows: equal value → alphabetical by first name.
- If a position is ever printed, competition ranking: 18, 18, 20 → 1, 2, 2, 4. Never "joint 2nd".
- A tie is never broken by words, by streak, or by time of day. Those are hidden second rankings.

### 5.5 The hide control

One switch, teacher-owned, in S4's roster menu: `Show the class board to students`. Default **off**.

- On: the H1 row appears and `/class` resolves.
- Off: the row disappears and `/class` returns to `/` with `Your teacher has not shared the class
  board.` No cached copy, no "previously on" state.
- Per-child opt-out in S9 removes the name entirely.
- A child cannot hide themselves, because the board shows no counts to hide. If a child asks, the
  teacher uses the S9 opt-out.

---

## 6. Exact copy

Indian classroom English. No exclamation marks, no praise filler, no "keep going", no "you've got
this", no "let's".

| Context | Copy |
|---|---|
| Streak, 2+ weeks | `4 weeks in a row` |
| Streak, 1 week | `1 week in a row` |
| Streak, 0 weeks | `This week: 0 days` then `One answer lights this week.` |
| Week card meta | `This week: 3 days` |
| Week card rest line | `Saturday and Sunday are rest days.` |
| Week card link | `My progress` |
| Streak sheet title | `Your streak` |
| Streak sheet rule | `A week counts when you answer at least one question. Saturday and Sunday are rest days.` |
| Streak sheet record | `Best: 6 weeks` |
| H1 milestone strip | `This week: 1,240 words. That is five times "Nutrition in plants".` |
| L7 milestone line | `Five times the words in "Nutrition in plants" this week.` |
| Progress title | `My progress` |
| Progress meta | `Aryan · Class 7B` |
| Words label | `This week` |
| Words unit | `words spoken` |
| Chapter-equivalent | `That is five times the words in "Nutrition in plants".` |
| Chapter-equivalent, 2× | `That is twice the words in "Nutrition in plants".` |
| Percentile, eligible | `You are in the top 10% of Class 7B for questions completed this week.` |
| Percentile, not eligible | (no line). Personal delta instead: `40 more words than last week.` |
| Percentile, no last week | (no line) |
| Records header | `Records` |
| Record rows | `Longest streak` / `6 weeks` / `Nov 18` · `Best week` / `1,240 words` / `This week` · `Most in one session` / `312 words` / `4 Dec` |
| Records empty | `Your first record appears after one full week.` |
| Progress gold | `Continue: Question 3 of 6` / `Start: Question 1 of 6` / `Practise your own chapter` / `Join a class` |
| Class board title | `Class 7B this week` |
| Class board legend | `A green mark means one or more questions this week.` |
| Class board empty | `No one has practised in Class 7B this week.` |
| Class board footer | `Your teacher decides whether this board is shown.` |
| Class board hidden (route) | `Your teacher has not shared the class board.` |
| Leaderboard section header | `Roster · 28` |
| Leaderboard sort | `By need` · `Most questions` · `Most words` |
| Leaderboard class line | `21 of 28 practised · 1,840 words this week` |
| Leaderboard teacher note | `Students do not see this list.` |
| Leaderboard row (desktop) | `Meera` · `18 of 24` · `412 words` · `Today` |
| Leaderboard row (mobile) | `Meera` / `Today` / `18 of 24 questions · 412 words` |
| Not started row | `Ishan` / `Not started` |
| Leaderboard empty | `No questions answered this week yet.` |
| Leaderboard error | `Part of the roster did not load.` + `Try again` |
| S9 percentile note | `Meera does not see this line.` |
| S9 board opt-out | `Keep this child off the class board` / `The name is removed for everyone, not blanked.` |

Say `questions completed`, not `score`. Say `words spoken`, not `output`. Say `weeks in a row`, not
`streak`. The word "streak" is allowed only as the sheet title `Your streak`.

---

## 7. What NOT to add

1. **A rank number for a child.** No position, no "7th of 28", no "you moved up 3 places".
2. **A podium, medals, top-3 cards, or a "champion" headline.**
3. **A bottom of the class.** No last place, no "needs the most help" sort, no red row, no zeros.
4. **A daily streak, streak freeze, repair, or gems.** The streak can end and the app stays quiet.
5. **A countdown.** No "streak ends in 4 hours", no midnight timer, no timezone trick.
6. **A notification that mentions loss or position.**
7. **XP, levels, leagues, tiers, badges, trophies, seals, or points conversion.** XP stays internal.
8. **Confetti, sound, flash, count-up numbers, or a flame flicker** on a streak or a milestone.
9. **Avatars, photos, roll numbers, or student IDs on any board.**
10. **A cross-class or school-wide comparison,** and no words-per-minute or accuracy percentile.
11. **A percentile for the bottom half,** for a class under 15 active children, or with a decimal.
12. **"Keep going", "You're on fire", "Amazing work", or any imperative after a statistic.**
13. **A second gold button** on `My progress`, L7, or S4.
14. **A leaderboard on E1, S10, or any recitation card.**
15. **A class-visible ranked list,** even if a teacher asks for one in the pilot.
16. **A flame in the app bar, the greeting row, the wordmark, or the app icon.**

---

## 8. What to draw next (for Stitch, when approved)

No new frames beyond these four, and two of them replace an existing frame rather than adding one.

| Frame | Action | Must prove |
|---|---|---|
| `Student Home` (H1) | **Replace** | Flame at 16px ink, one baseline with the count, no gold added, `My progress` link, chapter card still louder |
| `My Progress` | **New** | Four blocks, one gold, no chart, no badge grid, records as text |
| `Class Detail — Class 7B` (S4) | **Replace** | Sort control at 44px, class line, teacher note, no rank column, no podium |
| `Class Board — Class 7B` | **New, only if approved** | Alphabetical, 8px jade marks, no counts, no order |

Prompt additions, in the pack's voice: *"A 16px ink outline flame, stroke 2, sits directly before
the number. It is not orange, not filled, not animated, and not larger than the count. No podium, no
rank number, no medal, no avatar, no progress bar, no 'top 3'."*

---

## 9. Open decisions

1. Flame or no glyph (§1.4, options 1 and 2). Recommend: ship option 2 first, add the flame only if
   a usability test says the strip alone is not read as a streak.
2. Whether the class board ships at all in the pilot. Recommend: no. Teacher-only ordering answers
   the teacher's question without creating a child-facing comparison.
3. Whether `words spoken` counts transcript words (proposed) or matched words. Transcript words are
   honest and kinder; matched words are consistent with `84% of the words`.
4. Whether the 30-week cap is 30, 52, or a year label (`1 year in a row`).
