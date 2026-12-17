# Duolingo mobile app — required flows for MySenpai

Source: <https://pixlpin.com/apps/duolingo-sk95> (captured 2026-12-09/10).
18 flows, 195 screens. This is the scoped subset; the full library lives on
`research/duolingo-asset`. See `../REQUIRED.md` for the mapping and why each flow is here.

Each folder holds the screens in flow order plus `manifest.json` (alt text, Pixlpin screen id,
dimensions, original URL and filename).

| # | Tier | Flow | Screens | Files | Folder |
|---|------|------|---------|-------|--------|
| 1 | 1 | Onboarding | 20 | ok | [`001-onboarding`](./001-onboarding) |
| 2 | 1 | Choosing a learning goal | 9 | ok | [`002-choosing-a-learning-goal`](./002-choosing-a-learning-goal) |
| 5 | 1 | Home | 9 | ok | [`005-home`](./005-home) |
| 11 | 1 | Starting a lesson | 33 | ok | [`011-starting-a-lesson`](./011-starting-a-lesson) |
| 12 | 1 | Completing the first lesson | 28 | ok | [`012-completing-the-first-lesson`](./012-completing-the-first-lesson) |
| 13 | 1 | Completing a lesson | 13 | ok | [`013-completing-a-lesson`](./013-completing-a-lesson) |
| 14 | 1 | Completing a rapid review lesson | 7 | ok | [`014-completing-a-rapid-review-lesson`](./014-completing-a-rapid-review-lesson) |
| 17 | 1 | Completing a video call lesson | 13 | ok | [`017-completing-a-video-call-lesson`](./017-completing-a-video-call-lesson) |
| 18 | 1 | Completing a roleplay lesson | 19 | ok | [`018-completing-a-roleplay-lesson`](./018-completing-a-roleplay-lesson) |
| 24 | 1 | Explain my answer | 3 | ok | [`024-explain-my-answer`](./024-explain-my-answer) |
| 25 | 1 | Giving feedback | 4 | ok | [`025-giving-feedback`](./025-giving-feedback) |
| 26 | 1 | Streak | 5 | ok | [`026-streak`](./026-streak) |
| 27 | 1 | Personal streak | 7 | ok | [`027-personal-streak`](./027-personal-streak) |
| 109 | 1 | Reporting an issue | 3 | ok | [`109-reporting-an-issue`](./109-reporting-an-issue) |
| 32 | 2 | Leaderboard | 6 | ok | [`032-leaderboard`](./032-leaderboard) |
| 52 | 2 | Profile | 8 | ok | [`052-profile`](./052-profile) |
| 55 | 2 | Achievements | 4 | ok | [`055-achievements`](./055-achievements) |
| 60 | 2 | Settings | 4 | ok | [`060-settings`](./060-settings) |
