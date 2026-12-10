# Duolingo research (Pixlpin scrape)

Reference library of real Duolingo screens grouped by Pixlpin's own flows, ranked by how
directly each flow maps to MySenpai (voice tutor / recitation device).

- Source, web: <https://pixlpin.com/apps/duolingo> — 82 flows, 322 unique screens
- Source, mobile: <https://pixlpin.com/apps/duolingo-sk95> — 109 flows, 547 unique screens
- Captured: 2026-12-09/10

## Layout

```
research/duolingo/
  _html/            served HTML for both apps (flows + screens tabs)
  _data/            raw payloads, collected screen metadata, ranked flow JSON, indexes
  _scripts/         capture, rank, download and metadata tools
  _hires/           the 20 full-resolution images Pixlpin exposes in page metadata
  web/              web app, one folder per flow, ranked
  mobile/           iOS app, one folder per flow, ranked
  analysis/         flow-by-flow design notes and MySenpai reuse mapping
```

Every flow folder holds the screens in flow order plus `manifest.json` with: order, file,
alt text / name, Pixlpin screen id, width and height, original URL and original filename.
`README.md` inside `web/` and `mobile/` lists every flow with a file check.

## Ranking

Tier 1 is the core loop MySenpai actually needs: onboarding, placement, home/learn path,
starting and finishing a lesson, quiz feedback ("explain my answer", correct/incorrect),
streak, hearts/energy, guidebook and section progress.

Tier 2 is supporting surfaces: profile, avatars, achievements, leaderboards, quests, shop,
settings, dark mode, notifications, language/course changes, account and auth.

Tier 3 is monetisation, social, other subjects (chess/math/music), widgets and data controls.

## Web — top 30

| # | Flow | Screens | Folder |
|---|------|---------|--------|
| 1 | Onboarding | 13 | [`001-onboarding`](./001-onboarding) |
| 2 | Picking a course | 2 | [`002-picking-a-course`](./002-picking-a-course) |
| 3 | Answering the welcome questions | 10 | [`003-answering-the-welcome-questions`](./003-answering-the-welcome-questions) |
| 4 | Finding your level | 3 | [`004-finding-your-level`](./004-finding-your-level) |
| 5 | Placement quiz questions | 10 | [`005-placement-quiz-questions`](./005-placement-quiz-questions) |
| 6 | Placement quiz pairs and typing | 10 | [`006-placement-quiz-pairs-and-typing`](./006-placement-quiz-pairs-and-typing) |
| 7 | After the placement quiz | 10 | [`007-after-the-placement-quiz`](./007-after-the-placement-quiz) |
| 8 | Creating a profile | 8 | [`008-creating-a-profile`](./008-creating-a-profile) |
| 9 | Creating a profile | 8 | [`009-creating-a-profile`](./009-creating-a-profile) |
| 10 | Learn | 3 | [`010-learn`](./010-learn) |
| 11 | Learn page menus | 6 | [`011-learn-page-menus`](./011-learn-page-menus) |
| 12 | Guidebook | 3 | [`012-guidebook`](./012-guidebook) |
| 13 | Guidebook and sections | 3 | [`013-guidebook-and-sections`](./013-guidebook-and-sections) |
| 14 | Section detail | 4 | [`014-section-detail`](./014-section-detail) |
| 15 | Starting a lesson and reporting a question | 9 | [`015-starting-a-lesson-and-reporting-a-question`](./015-starting-a-lesson-and-reporting-a-question) |
| 16 | Completing a lesson | 19 | [`016-completing-a-lesson`](./016-completing-a-lesson) |
| 17 | Completing a quiz | 25 | [`017-completing-a-quiz`](./017-completing-a-quiz) |
| 18 | Review a lesson | 2 | [`018-review-a-lesson`](./018-review-a-lesson) |
| 19 | Finishing a lesson | 6 | [`019-finishing-a-lesson`](./019-finishing-a-lesson) |
| 20 | Reporting a question | 4 | [`020-reporting-a-question`](./020-reporting-a-question) |
| 21 | Completing a lesson (letters) | 17 | [`021-completing-a-lesson-letters`](./021-completing-a-lesson-letters) |
| 22 | Letters | 2 | [`022-letters`](./022-letters) |
| 23 | Letters, practice, quests and shop | 5 | [`023-letters-practice-quests-and-shop`](./023-letters-practice-quests-and-shop) |
| 24 | Starting a Legendary challenge | 7 | [`024-starting-a-legendary-challenge`](./024-starting-a-legendary-challenge) |
| 25 | Completing a legend challenge | 13 | [`025-completing-a-legend-challenge`](./025-completing-a-legend-challenge) |
| 26 | Finishing a Legendary challenge | 6 | [`026-finishing-a-legendary-challenge`](./026-finishing-a-legendary-challenge) |
| 27 | Maintaining streak | 6 | [`027-maintaining-streak`](./027-maintaining-streak) |
| 28 | Streak | 4 | [`028-streak`](./028-streak) |
| 29 | Refilling hearts | 2 | [`029-refilling-hearts`](./029-refilling-hearts) |
| 30 | Shop | 3 | [`030-shop`](./030-shop) |

## Mobile — top 30

| # | Flow | Screens | Folder |
|---|------|---------|--------|
| 1 | Onboarding | 20 | [`001-onboarding`](./001-onboarding) |
| 2 | Choosing a learning goal | 9 | [`002-choosing-a-learning-goal`](./002-choosing-a-learning-goal) |
| 3 | Creating a profile | 16 | [`003-creating-a-profile`](./003-creating-a-profile) |
| 4 | Completing a profile | 5 | [`004-completing-a-profile`](./004-completing-a-profile) |
| 5 | Home | 9 | [`005-home`](./005-home) |
| 6 | Sections | 3 | [`006-sections`](./006-sections) |
| 7 | Choosing a section | 2 | [`007-choosing-a-section`](./007-choosing-a-section) |
| 8 | Section detail | 4 | [`008-section-detail`](./008-section-detail) |
| 9 | Unit guidebook | 4 | [`009-unit-guidebook`](./009-unit-guidebook) |
| 10 | Skipping a unit | 8 | [`010-skipping-a-unit`](./010-skipping-a-unit) |
| 11 | Starting a lesson | 33 | [`011-starting-a-lesson`](./011-starting-a-lesson) |
| 12 | Completing the first lesson | 28 | [`012-completing-the-first-lesson`](./012-completing-the-first-lesson) |
| 13 | Completing a lesson | 13 | [`013-completing-a-lesson`](./013-completing-a-lesson) |
| 14 | Completing a rapid review lesson | 7 | [`014-completing-a-rapid-review-lesson`](./014-completing-a-rapid-review-lesson) |
| 15 | Completing a story lesson | 14 | [`015-completing-a-story-lesson`](./015-completing-a-story-lesson) |
| 16 | Completing a radio lesson | 14 | [`016-completing-a-radio-lesson`](./016-completing-a-radio-lesson) |
| 17 | Completing a video call lesson | 13 | [`017-completing-a-video-call-lesson`](./017-completing-a-video-call-lesson) |
| 18 | Completing a roleplay lesson | 19 | [`018-completing-a-roleplay-lesson`](./018-completing-a-roleplay-lesson) |
| 19 | Completing a game lesson | 12 | [`019-completing-a-game-lesson`](./019-completing-a-game-lesson) |
| 20 | Completing a legendary level | 10 | [`020-completing-a-legendary-level`](./020-completing-a-legendary-level) |
| 21 | Completing a lesson (chess) | 8 | [`021-completing-a-lesson-chess`](./021-completing-a-lesson-chess) |
| 22 | Completing a lesson (music) | 10 | [`022-completing-a-lesson-music`](./022-completing-a-lesson-music) |
| 23 | Completing a song lesson | 9 | [`023-completing-a-song-lesson`](./023-completing-a-song-lesson) |
| 24 | Explain my answer | 3 | [`024-explain-my-answer`](./024-explain-my-answer) |
| 25 | Giving feedback | 4 | [`025-giving-feedback`](./025-giving-feedback) |
| 26 | Streak | 5 | [`026-streak`](./026-streak) |
| 27 | Personal streak | 7 | [`027-personal-streak`](./027-personal-streak) |
| 28 | Shop | 5 | [`028-shop`](./028-shop) |
| 29 | Energy | 3 | [`029-energy`](./029-energy) |
| 30 | Purchasing a timer boost | 5 | [`030-purchasing-a-timer-boost`](./030-purchasing-a-timer-boost) |

## Resolution note

Pixlpin serves 480px-wide WebP previews to the page. The full-resolution `-lg-` files only
come from the per-account download endpoint, capped at 20/day, so `web/` and `mobile/` use the
480px previews. `_hires/` contains the 20 originals that the page metadata exposes publicly
(onboarding + start of the placement quiz).

## Rebuild

```
node _scripts/probe.mjs <app-page-url> _data/<app>-raw.json      # flows + screen ids
node _scripts/capture-html.mjs <app-page-url> _html/<app>-flows.html
node _scripts/assemble.mjs _data/<app>-raw.json _data/<app>-screens.json _data/<app>-flows.json
node _scripts/rank.mjs _data/<app>-flows.json web|mobile _data/<app>-ranked.json
node _scripts/download.mjs _data/<app>-ranked.json web|mobile
node _scripts/metadata.mjs _data/<app>-ranked.json web|mobile "<Label>"
```

Screenshots are Duolingo's; this folder is internal design reference only.
