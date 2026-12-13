# Test credentials (seeded demo, password for all: `mysenpai123`)

| Role | Email | Sees |
|---|---|---|
| Student | `aryan@mysenpai.app` | both classes; has review states once a session ends |
| Teacher (Science) | `meera@mysenpai.app` | her class, her chapters |
| Teacher (Hindi/Marathi) | `lata@mysenpai.app` | her class, her chapters |

Seeding requires `APP_ENV=dev` (or `test`) and `SEED_DEMO=true`. The login page exposes demo
buttons for Aryan/Meera in dev builds only.

Seeded state on the preview right now (13 Dec 2026 session): Aryan has 1 due review question
(a partial "plants use sunlight" answer on chp-nutrition), so the home review card and
`GET /api/review/due` return a nonzero count. If the card is missing, end any chapter session
with an unfinished answer to regenerate a due row.
