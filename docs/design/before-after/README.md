# Before / after screens — PR for desktop homogenisation + landing lockup

Captured 13 Dec 2026. **Before** = deployed `main` on
<https://mysenpai-tutor.vercel.app> (commit `9b22263`). **After** = this branch
(`feat/desktop-width-1440`) on the local demo stack. All at 1440x900 CSS
pixels unless named `-390`.

Same routes and accounts on both sides (`aryan@mysenpai.app` student,
`meera@mysenpai.app` teacher, password `mysenpai123`). Data differs where the
environments differ (different databases): XP/streak values on Home, the
demo-chapter title wording, and session statistics. Screen state was matched
wherever the data allows:

- Review picker: prod Aryan has nothing due (empty state, 640px) while the
  local demo data has 5 due (720px) — the pair shows both states on purpose.
- Report / teacher session: different completed sessions on the same
  chapter (prod 1 of 6; local 3 of 6).
- Learn, Recite setup, Upload screens are pixel-identical by design — their
  measures (1040 document, 1120 setup, 720 upload) are deliberate and were
  measured to read best unchanged.

Frame widths measured during capture (before → after):

| Screen | Before | After |
|---|---|---|
| Login / Signup (desktop split) | mark only, centred split | brand lockup, top-aligned |
| Login (390px) | bare 28px mark | rounded tile + wordmark |
| Student home | 1040 | 1440 |
| Learn | 1040 | 1040 (unchanged) |
| Recite setup | 1120 | 1120 (unchanged) |
| Spaced review picker | 640 | 720 |
| Session report | 760 | 1040 |
| Upload (student + teacher) | 720 | 720 (unchanged) |
| Teacher studio / class / student | 1440 | 1440 (unchanged) |
| Teacher chapter / session review | 880 | 1440 |

Decision register: D28 (measure scale), D24 R2 as amended (auth lockup).
