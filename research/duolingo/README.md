# Duolingo research — required flows

Scoped reference library of real Duolingo screens for MySenpai's core loop. This branch contains
**the flows MySenpai is studying now**: onboarding, the lesson and speaking loop, feedback,
completion, streak, settings, and reporting. Leaderboard, profile, and achievements are reference
only; the contract bans child rank and XP.

- Web source: <https://pixlpin.com/apps/duolingo> — 14 flows, 122 screens
- Mobile source: <https://pixlpin.com/apps/duolingo-sk95> — 18 flows, 195 screens
- Captured: 2026-12-09/10
- Full library (82 web + 109 mobile): branch `research/duolingo-asset`

## Scope

`REQUIRED.md` is the source of truth. It maps each MySenpai surface to a mobile flow and its desktop
counterpart, and records the two mobile-only flows (video call and roleplay) that have no web
equivalent in the library.

Do not add chess, math, music, songs, stories, radio, widgets, subscriptions, or social flows to this
branch. They are reference only and live on `research/duolingo-asset`.

## Layout

```
research/duolingo/
  REQUIRED.md       the required set and the mobile -> desktop map
  analysis/         reuse map, mobile observations, Duolingo patterns
  web/              14 flows, one folder each, ranked
  mobile/           18 flows, one folder each, ranked
```

Every flow folder holds the screens in flow order plus `manifest.json` with: order, file, alt text /
name, Pixlpin screen id, width and height, original URL and original filename. `README.md` inside
`web/` and `mobile/` lists every flow with a file check.

## Verification

Every required flow has its full screen set on disk:

- 18 mobile flows, 195 screens, 0 missing.
- 14 web flows, 122 screens, 0 missing.
- The two mobile-only flows are complete: 13 video-call screens, 19 roleplay screens.

## Reading order

1. `REQUIRED.md` — what is in scope and what each desktop counterpart adds.
2. `analysis/mysenpai-reuse.md` — the surface-by-surface reuse map.
3. `analysis/mobile-patterns.md` — what the phone changes.
4. `analysis/duolingo-patterns.md` — the cross-cutting patterns and anti-patterns.
