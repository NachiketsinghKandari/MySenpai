# Required Duolingo flows

> **The design contract wins.** `docs/design/DECISIONS.md` is authoritative. This file scopes the
> Duolingo reference; it does not authorize a surface the contract bans.

The capture is complete: **82 web flows / 322 unique screens** and **109 mobile flows / 547 unique
screens**. Every screen in the required set below is present; no required flow has a missing image.

This file is the scope for MySenpai. The rest of the library stays as reference, but analysis,
review, and any PR should use only the surfaces listed here.

## The rule

- Pick a mobile flow only if it maps to a surface MySenpai is building now.
- Every chosen mobile flow must have its desktop counterpart captured too.
- Two flows are genuinely mobile-only: the video call and the roleplay lesson. They have no web
  equivalent in the library, so they are carried as mobile evidence and marked as such.
- Do not add chess, math, music, songs, stories, radio, widgets, subscriptions, social, or leagues
  to the required set. They are reference only.

## Required set

| MySenpai surface | Mobile flow | Screens | Desktop counterpart | Screens | Status |
|---|---|---:|---|---:|---|
| Onboarding | `mobile/001-onboarding` | 20 | `web/001-onboarding` | 13 | complete |
| Choosing a learning goal | `mobile/002-choosing-a-learning-goal` | 9 | `web/003-answering-the-welcome-questions` | 10 | complete |
| Home and path | `mobile/005-home` | 9 | `web/010-learn` | 3 | complete |
| Starting a lesson | `mobile/011-starting-a-lesson` | 33 | `web/015-starting-a-lesson-and-reporting-a-question` | 9 | complete |
| First lesson and speaking loop | `mobile/012-completing-the-first-lesson` | 28 | `web/016-completing-a-lesson` | 19 | complete |
| Completing a lesson | `mobile/013-completing-a-lesson` | 13 | `web/019-finishing-a-lesson` | 6 | complete |
| Rapid review and progress track | `mobile/014-completing-a-rapid-review-lesson` | 7 | `web/017-completing-a-quiz` | 25 | complete |
| Video call (tap-to-speak) | `mobile/017-completing-a-video-call-lesson` | 13 | — | — | mobile only |
| Roleplay (transcribe-edit-send) | `mobile/018-completing-a-roleplay-lesson` | 19 | — | — | mobile only |
| Explain my answer | `mobile/024-explain-my-answer` | 3 | `web/017-completing-a-quiz` | 25 | complete |
| Giving feedback and report | `mobile/025-giving-feedback` | 4 | `web/020-reporting-a-question` | 4 | complete |
| Streak | `mobile/026-streak` | 5 | `web/027-maintaining-streak` | 6 | complete |
| Personal streak | `mobile/027-personal-streak` | 7 | `web/028-streak` | 4 | complete |
| Leaderboard | `mobile/032-leaderboard` | 6 | `web/054-leaderboards` | 3 | complete |
| Profile and stats | `mobile/052-profile` | 8 | `web/033-profile` | 6 | complete |
| Achievements | `mobile/055-achievements` | 4 | `web/034-profile-achievements-and-friends` | 5 | complete |
| Settings | `mobile/060-settings` | 4 | `web/038-settings` | 9 | complete |
| Reporting an issue | `mobile/109-reporting-an-issue` | 3 | `web/020-reporting-a-question` | 4 | complete |

**Required total:** 15 mobile flows with a desktop counterpart across 14 unique desktop flows, plus
2 mobile-only flows. **195 mobile screens** and **122 unique desktop screens** in the scoped set.

## What the desktop counterparts add

- `web/001` and `web/003`: the wide onboarding rail, the two-column question layout, the disabled
  to enabled commit.
- `web/010` and `web/015`: the desktop path, the pre-flight card, the report affordance.
- `web/016` and `web/019`: the wide completion stack, the review-before-continue pair, the stat
  cards, and the accuracy line.
- `web/017`: the long quiz feedback loop, the explanation sheet, and the per-item correction.
- `web/020`: the report taxonomy.
- `web/027` and `web/028`: the streak calendar and the streak detail on a wide canvas.
- `web/054`: the league table and promotion band.
- `web/033` and `web/034`: the profile header, the stat grid, and the achievement rows.
- `web/038`: the settings groups and the comfort toggles.

## Verification

From `research/duolingo/`:

```bash
python3 - <<'PY'
import json, pathlib
root = pathlib.Path(".")
rows = [
  ("001-onboarding", "001-onboarding"),
  # ... see the table above
]
for mobile, web in rows:
    for folder in (f"mobile/{mobile}", f"web/{web}"):
        d = json.loads((root/folder/"manifest.json").read_text())
        missing = [s["order"] for s in d["screens"] if not s.get("present", False)]
        print(folder, len(d["screens"]), "missing", missing)
PY
```

A flow is complete when the manifest lists every screen with `"present": true` and the folder
contains the matching `.webp` file.

## Reference only — do not port

The leaderboard, profile/stats, and achievements rows are here to study mechanics, not to build a
child rank. The contract bans percentile, rank, league, XP, crowns, and podium. The class board, if
used at all, is teacher-gated, participation-only, alphabetical, and off by default.
