# Duolingo web app — required flows for MySenpai

Source: <https://pixlpin.com/apps/duolingo> (captured 2026-12-09/10).
14 flows, 122 screens. This is the scoped subset; the full library lives on
`research/duolingo-asset`. See `../REQUIRED.md` for the mapping and why each flow is here.

Each folder holds the screens in flow order plus `manifest.json` (alt text, Pixlpin screen id,
dimensions, original URL and filename).

| # | Tier | Flow | Screens | Files | Folder |
|---|------|------|---------|-------|--------|
| 1 | 1 | Onboarding | 13 | ok | [`001-onboarding`](./001-onboarding) |
| 3 | 1 | Answering the welcome questions | 10 | ok | [`003-answering-the-welcome-questions`](./003-answering-the-welcome-questions) |
| 10 | 1 | Learn | 3 | ok | [`010-learn`](./010-learn) |
| 15 | 1 | Starting a lesson and reporting a question | 9 | ok | [`015-starting-a-lesson-and-reporting-a-question`](./015-starting-a-lesson-and-reporting-a-question) |
| 16 | 1 | Completing a lesson | 19 | ok | [`016-completing-a-lesson`](./016-completing-a-lesson) |
| 17 | 1 | Completing a quiz | 25 | ok | [`017-completing-a-quiz`](./017-completing-a-quiz) |
| 19 | 1 | Finishing a lesson | 6 | ok | [`019-finishing-a-lesson`](./019-finishing-a-lesson) |
| 20 | 1 | Reporting a question | 4 | ok | [`020-reporting-a-question`](./020-reporting-a-question) |
| 27 | 1 | Maintaining streak | 6 | ok | [`027-maintaining-streak`](./027-maintaining-streak) |
| 28 | 1 | Streak | 4 | ok | [`028-streak`](./028-streak) |
| 33 | 2 | Profile | 6 | ok | [`033-profile`](./033-profile) |
| 34 | 2 | Profile, achievements and friends | 5 | ok | [`034-profile-achievements-and-friends`](./034-profile-achievements-and-friends) |
| 38 | 2 | Settings | 9 | ok | [`038-settings`](./038-settings) |
| 54 | 2 | Leaderboards | 3 | ok | [`054-leaderboards`](./054-leaderboards) |
