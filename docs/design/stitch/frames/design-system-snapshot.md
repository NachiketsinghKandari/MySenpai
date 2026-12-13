---
name: "MySenpai — Marigold & Ink"
description: "A calm, paper-first design system for MySenpai, evoking a child's notebook on a warm desk."
---

## Overview

MySenpai is a school product where a child practises a textbook chapter out loud and a teacher sees what landed. The **Marigold & Ink** design system feels like a child's notebook resting on a warm desk: cream paper, near-black ink, one marigold primary action, jade for steady progress, and brick for errors.

The visual language is flat paper with hairline rules and generous breathing room. It deliberately avoids gamified noise—no mascots, no XP, no confetti, no gradients, no glassmorphism, no blur, no glow, no blobs, no doodles, no 3D, no textures, and no emoji. The flame is a mark, not a character; the teacher ordering is not a child rank; and the optional class board is off by default.

### Do's and Don'ts

- **One primary action per screen:** Marigold fill (`action`), ink label (`action-ink`), `13px` radius, `48px` height, and a `3px` `action-text` (`#7A4E00`) bottom ledge. Secondary actions are quiet bordered buttons or ink text links. Never place two marigold buttons on one screen or two links to the same destination.
- **Gold is fill only:** Never use `#F2B134` as text, border, tint, or glow.
- **One paper card per section:** `surface` fill, `1px` `line` border, `20px` radius, and one soft shadow. Never nest a card inside a card.
- **Touch targets and grid:** Minimum `44px` interactive targets. `20px` outer horizontal gutter. All spacing strictly on `4 / 8 / 12 / 16 / 24 / 32 / 48`.
- **Icons:** Lucide outline icons only, `20px` or `24px`, at most one per row. Never use emoji.
- **Copy:** Indian classroom English (`class`, `chapter`, `question`, `answer`), with status labels `"Complete"` (jade, 100%), `"One more pass"` (mustard, 50–99%), and `"Full pass"` (brick, 0–49%). Sentence case everywhere. No praise, no filler, no exclamation marks.

## Colors

Light mode only. Every color is fixed to the warm paper-and-ink palette below.

- **Paper (`paper`, `paper-deep`):** Warm cream desk and notebook stock.
- **Surface (`surface`):** Crisp off-white card sheet resting on the paper.
- **Ink (`ink`, `ink-soft`, `muted`):** Near-black fountain-pen ink for headings and body, softened tones for metadata and secondary notes.
- **Action (`action`, `action-hover`, `action-pressed`, `action-disabled`, `action-ink`, `action-text`):** Marigold primary button states: Rest (`#F2B134` fill, `#1C1B18` label, `3px` `#7A4E00` bottom ledge); Hover (`#E6A52A` fill, same label, `3px` ledge); Pressed (`#D99A1F` fill, same label, ledge collapses to `1px` and button moves down `2px`); Disabled (`#EFD9A6` fill, `#5E5A50` label, no ledge, no hover or press, with a muted reason line below); Focus (`2px` `#1C1B18` ring with `2px` `paper` offset).
- **Semantic (`progress`, `partial`, `error`, `line`):** Status-only colors for the numbered question rail and alerts (never used on buttons): Complete 100% (`progress` `#2F6B4F` fill, `surface` `#FFFDF7` number); Partial 50–99% (`partial` `#C98A00` fill, `ink` `#1C1B18` number); Low 0–49% (`error` `#B3402E` fill, `surface` `#FFFDF7` number); Current (`surface` fill, `2px` `progress` ring, `ink` number—or keeps its coverage fill with the `2px` `progress` ring if already attempted); Unasked (`surface` fill, `1px` `line` border, `ink` number). A small label sits beneath the rail (e.g. `Question 3 of 6 - 72%` or `2 of 6 complete - 72% of words`). The rail scrolls horizontally only when there are more than 6 questions; the page never scrolls horizontally.

```yaml
colors:
  paper: "#F6EFDF"
  paper-deep: "#EFE5D2"
  surface: "#FFFDF7"
  ink: "#1C1B18"
  ink-soft: "#3E3A33"
  muted: "#5E5A50"
  action: "#F2B134"
  action-hover: "#E6A52A"
  action-pressed: "#D99A1F"
  action-disabled: "#EFD9A6"
  action-ink: "#1C1B18"
  action-text: "#7A4E00"
  progress: "#2F6B4F"
  partial: "#C98A00"
  error: "#B3402E"
  line: "#1C1B1824"
```

## Typography

A dual-font pairing: **Crimson Pro** (a warm Old Style serif substituting on Google Fonts for Iowan Old Style / Palatino / Georgia) for greetings, chapter titles, questions, and numbers; **Nunito** for body copy, labels, and controls. Sentence case everywhere.

Icons: Lucide

```yaml
typography:
  headline-lg:
    fontFamily: "Crimson Pro"
    fontSize: 26px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.2px
  headline-md:
    fontFamily: "Crimson Pro"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.1px
  numeral:
    fontFamily: "Crimson Pro"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
  body-lg:
    fontFamily: "Nunito"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
  body-md:
    fontFamily: "Nunito"
    fontSize: 15px
    fontWeight: 500
    lineHeight: 22px
  body-sm:
    fontFamily: "Nunito"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
  label-md:
    fontFamily: "Nunito"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
  label-sm:
    fontFamily: "Nunito"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
```

## Layout & Spacing

Mobile-first single column (`390px` viewport) with a `20px` horizontal gutter. On desktop (`1440x900`), student content sits centred inside one `640px` column on `paper`, and teacher content uses a `240px` rail plus an `880px` column—keeping the same `20px` grid, the same single marigold action, no new sections, and no stretched mobile cards. All spacing uses the `4 / 8 / 12 / 16 / 24 / 32 / 48` scale.

```yaml
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  gutter: 20px
  xl: 24px
  2xl: 32px
  3xl: 48px
```

## Elevation & Depth

Flat paper hierarchy. Cards sit on `paper` (`#F6EFDF`) with a `surface` (`#FFFDF7`) fill, a `1px` `line` border, and a single subtle ambient shadow (`0 2px 8px rgba(28, 27, 24, 0.05)`). The primary marigold button uses a crisp `3px` solid `#7A4E00` bottom ledge rather than a blurred drop shadow. Every screen carries one 1px paper rule at `rgba(28,27,24,.02)` on a 28px pitch, starting 18px from the top and fixed to the viewport. One strength everywhere: no grain, no margin rule, no second ruling value, no clear masks.

## Shapes

Rounded notebook corners: `20px` on section cards, `13px` on the primary marigold button and quiet bordered buttons, `8px` on inline banners and state pills, and `9999px` on progress circles and day indicators.

```yaml
rounded:
  sm: 8px
  button: 13px
  card: 20px
  full: 9999px
```

## Motion & Micro-interaction

Quiet and immediate. Button presses depress the `3px` ledge on `:active` within `100ms`; focus rings appear crisply without animation delay. Nothing bounces, and `prefers-reduced-motion` is respected.

- **Skeleton shimmer:** Loading blocks use `paper-deep` (`#EFE5D2`) with a moving `8%` lighter highlight (`1.4s linear infinite`). The text bars inside the skeleton shimmer too, not only the card. The status line (`"Opening your chapter..."`) stays static and readable. `prefers-reduced-motion` shows static blocks with no sweep. Shimmer is allowed only on skeletons; never use gradients on real content.

```yaml
motion:
  press:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Tone:** Calm, direct, respectful of the student's focus.
- **Capitalisation:** Sentence case across all headings, buttons, and labels.
- **Terminology:** Use *class*, *chapter*, *question*, *answer*, *rest days*, and status labels `"Complete"` (jade, 100%), `"One more pass"` (mustard, 50–99%), and `"Full pass"` (brick, 0–49%).
- **No praise or filler:** Never say "Great job!", "Awesome!", or use exclamation marks.
- **States:** Loading, empty, error, disabled, focus, and offline states are plain-spoken and tell the student what happened and what they can do next.

## Mic Control

The recitation mic is one control: an **88px rounded square** (20px radius) with a **34px ink microphone**. It is a button, not a character. One tap starts listening; the same tap stops the turn. There is no separate stop control and no mascot.

| State | Control | Label |
|---|---|---|
| Idle | `surface` fill, 1px `line`, ink mic, 3px ink ledge at 10% | `Tap to answer` |
| Listening | brick (`error` `#B3402E`) fill, 20px `surface` stop square, 3px `#8C2F21` ledge | `Listening` |
| Checking | `paper-deep` fill, three ink dots, non-interactive | `Checking your answer…` |
| Mic off | `paper-deep` fill, `muted` mic, 3px brick slash | `Mic off`; `Type instead` stays |
| Error | 2px brick ring, ink mic | `Try again` |
| Disabled | 45% opacity, no ledge | `Waiting` |

- 88px on mobile, 72px in the desktop dock (16px radius, 28px glyph); never below 56px. The whole button is the target.
- Press moves the button 2px and drops the ledge to 1px. Focus is a 2px ink ring at 4px offset.
- No shake, bounce, pulse, waveform on the button, or marigold fill. The waveform lives in the card status line.
- `prefers-reduced-motion: reduce` keeps the final state and removes the dot animation.

## Audio Controls

- **Sound toggle:** a 44px transparent icon button in the app bar, `volume-2` / `volume-x` at 20px ink, 8px radius, hover `paper-deep`, 2px ink focus ring at 2px offset. Label `Toggle sound`; `aria-pressed` reflects the state. It is the only mute control.
- **Inline replay:** a 44px-minimum quiet control, 20px `volume-2` or `play` icon plus a 14px/600 ink label, 8px radius, 2px ink focus ring at 2px offset. Label `Hear it again` or `Hear answer`. Never marigold and never a second primary action.
- **Primary player:** when a screen's single job is to play a recording (the teacher's session detail), the full-width marigold primary may carry a 20px `play` icon and `Play the recording`. This is the screen's one action, not a second replay style.
- **Inline voice input:** a 44px rounded square (13px radius) with a 20px ink mic, `surface` fill and 1px `line`. Used only inside a text composer (Ask Senpai); it is not the recitation mic.

## Account Avatar Button

A `36px` circle with `paper-deep` (`#EFE5D2`) fill, `1.5px` `ink` hairline border, and a serif initial `"A"` in `ink`, centred inside a `44px` tap target. It sits at the top right of student screens outside recitation, replacing the `"More"` text button, and opens *Your Account*. No photo, no name on mobile, and never marigold.

## Focus Mode

While reciting, hide the account avatar, app navigation, and week strip. Keep only the close control, the question number, the sound toggle, the question card, and the mic dock. The dock respects `env(safe-area-inset-bottom)`. The same layout works as a mobile app and as a mobile browser page: `390px`, no horizontal scroll, minimum `44px` targets, and no hover-only controls.

## StreakMark

A `16px` Lucide `flame` outline icon (`stroke-width="2"` in `ink` `#1C1B18`), never filled, never coloured, and never animated. Beside it on one baseline sit a serif count at `20px` and `"weeks in a row"` at `13px` `ink-soft`.

- **States:** `0` weeks = hidden (never `"0"`); `1` = `"1 week in a row"`; `2–29` = numeric count + `"weeks in a row"`; `30+` = `"30+"` + `"weeks in a row"`.
- **Placement:** Always sits beside a number, never alone, never above `20px`, and never in the app bar or while reciting. The flame is a mark, not a character.

## Leaderboard Rows

Used for teacher-only roster ordering (not a child rank; the optional class board is off by default).

- **Top three (`Most questions` / `Most words`):** `80px` rows with name at `20px` serif `ink`, primary metric at `20px` serif tabular `ink`, secondary metric at `13px` `muted`, and last recitation at `13px` `muted` right-aligned. The first row gets a `3px` `progress` jade left edge; rows 2 and 3 get a `1px` `progress` jade left hairline.
- **Rows 4+:** `56px` rows with `15px` name, `13px` metrics, and `13px` `muted` last recitation right-aligned.
- **Restraint:** No rank numbers, no medals, no crowns, no avatars, no gold, and no percentage.

## MilestoneCard

A `surface` card with a `13px` `muted` label, a serif `32px` tabular number, a `16px` `ink` unit label, and one `15px` `ink-soft` comparison line (such as `"That is five times the words in 'Nutrition in plants'."`). No badge, no confetti, and no progress ring.

## Percentile Line

A `15px` `ink` line used only on *My progress* and the teacher's class summary. Always names both the metric and the period, appears for the top half only, never says `"keep going"`, and never appears on the home screen or while reciting.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`, `question-rail`, `streak-mark`, `milestone-card`, `leaderboard-rows`
- **Mic Control** → `@components/mic-button.html` — `mic-idle`, `mic-listening`, `mic-checking`, `mic-off`, `mic-error`, `mic-disabled`
- **Audio Controls** → sound toggle (`volume-2` / `volume-x`, 44px), inline replay (`volume-2` or `play` + label), primary player, inline voice input (`mic`, 44px). Each reuses the mic-control focus ring and the 8px/13px radius scale.
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
