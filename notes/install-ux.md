# Install app: one row in the account popover

> Historical record — install-UX proposal. The shipped placement differs (login page + account popover); see `notes/pwa-implementation.md`.

Design proposal for MySenpai, 5 Dec 2026. No app code is changed by this note.

## The decision

There is one install entry point: a quiet **Install app** row at the bottom of the account
popover, above **Sign out**, on every signed-in page that has the header, for students and
teachers. On iOS the same row reads **Add to Home Screen** and opens a three-step dialog. On
Chromium it appears only after `beforeinstallprompt` and calls the native prompt. Everywhere else
it is absent.

There is no header button, no home or studio card, no login-page link, no banner, no badge, and no
persistent "Installed" state. A dismissal snoozes the row for 30 days. The iOS dialog is the row's
detail view, not a second placement.

## Placement

**Primary:** the account popover. **Secondary:** none.

### Why the account popover

- It is the only app-level surface on every signed-in page. The header has brand + nav + account;
  the popover already holds identity, class/XP/streak facts, role, and Sign out. Install is an
  app-level, one-time action, so it belongs in the popover's action group, not in the page's
  content.
- It costs the header nothing. At 320px the header is already a 36px mark + wordmark, one nav
  pill, and a 39px avatar button. A fourth control would wrap or push targets below 44px. The
  install row lives one tap inside, where the popover has 280px of width and full labels.
- It survives the mobile label collapse. At ≤820px `.profile-button-copy` is hidden, so the
  trigger is an avatar + chevron. The popover row keeps its visible label; an icon-only install
  control on the trigger would not.
- It cannot shift the page. The popover is `position: absolute`; adding or removing a row changes
  only the overlay's height. That is the layout-shift answer. The same holds if
  `beforeinstallprompt` arrives while the popover is open: the overlay grows, the page does not.
- It is role-neutral. Student home and teacher studio share `AppHeader`; one row serves both with
  no role-specific copy.

### Against the three rules

- **One primary action per view.** The row is ink text in a closed popover, not a gold button. The
  page's gold CTA remains the only primary action; installing never competes with starting today's
  recitation.
- **Never the same destination twice above the fold.** There is one entry point, inside a
  disclosure. Nothing on the page links to install; the row is not visible until the popover opens.
- **The account popover's role.** It already holds identity, facts, and one action. Install joins
  the action group as a second, quieter utility; it does not become a page banner or a second
  navigation.

### Rejected placements

| Placement | Why not |
| --- | --- |
| Header button | Crowds 320px; adds a fourth control; appears on every page and competes with the page's one action; duplicates the popover if both exist. |
| Home or studio section | Home's job is "start today's recitation"; studio's is "read the class". An install card or banner is a second action, needs a student and teacher variant, and shifts content when it disappears. |
| Login page | Login has one job. An install link there splits the first-run flow and creates a second entry point. The browser's own install path still exists for a signed-out user; the app does not add a second one. The iOS storage-isolation cost is named in the dialog instead (one extra sign-in). |
| Account popover | **Chosen.** See above. |

No secondary surface. If discovery becomes a real problem, the answer is one one-time line, not a
permanent banner. That is not this change.

## Visibility state machine

### Detection order

1. `isAppWindow()` → absent. Check `navigator.standalone === true`, then `display-mode:
   standalone`, `minimal-ui`, and on iOS `fullscreen` (WebKit bug 264218).
2. Snooze active → absent.
3. In-app browser (Facebook, Instagram, WhatsApp, LinkedIn, X, Google app, Android WebView) →
   absent. The share sheet may not offer Add to Home Screen; a dead-end instruction is worse than
   no control.
4. iOS/iPadOS (any WebKit browser, including Chrome, Edge, Firefox, Orion) → instructions row.
5. Captured `beforeinstallprompt` → Chromium install row.
6. Otherwise → absent.

`beforeinstallprompt` is captured in `index.html` before React mounts (research §4), so a fast
load or a post-sign-in navigation does not miss it. The hook listens for `appinstalled` and for
`change` on the display-mode media queries.

### States

| State | Row | Label | Activation | Persisted |
| --- | --- | --- | --- | --- |
| Standalone app window (iOS home screen, installed desktop app) | absent | — | — | none |
| Chromium, `beforeinstallprompt` captured, not snoozed | shown | `Install app` | Call `prompt()` first, then close the popover; await `userChoice` | none yet |
| Chromium, accepted | absent | — | — | in-memory `installedThisSession`; no persisted installed flag |
| Chromium, dismissed | absent for 30 days | — | — | `mysenpai:install-snoozed-until` |
| Chromium, prompt spent / stale / rejects | absent until a new event | — | toast **Could not open the install dialog. Try again.** on reject; clear the saved event | no snooze |
| Chromium, `appinstalled` from browser UI | absent | — | close the popover if open | in-memory only |
| Chromium, no event yet (first visit, incognito, not promotable) | absent | — | — | none |
| iOS/iPadOS, in a browser tab, not snoozed | shown | `Add to Home Screen` | Close the popover; open the three-step dialog | none yet |
| iOS, dialog closed by the user | absent for 30 days | — | — | `mysenpai:install-snoozed-until` |
| iOS, standalone | absent | — | — | none |
| iOS, in-app browser | absent | — | — | none |
| Non-iOS Firefox (desktop/Android) | absent | — | — | none |
| Desktop Safari / other non-Chromium desktop | absent | — | — | none |
| Android/desktop Chromium | same as Chromium rows | `Install app` | native prompt | same |
| Offline / API unreachable | same as platform | same | no API call; iOS dialog works; Chromium prompt failure → toast | same |
| Installed, then uninstalled | Chromium: only after a new `beforeinstallprompt`; iOS: row present whenever not standalone (no reliable detection) | — | — | none |
| Snoozed | absent until the date passes; then re-evaluate | — | — | key expires |

Platform notes:

- **Non-iOS Firefox** is hidden because Add to Home Screen creates a bookmark shortcut, not a
  standalone app. Promising an install would be false.
- **Desktop Safari** is hidden because Add to Dock is browser-owned, has no prompt API, and would
  need a second instruction variant for a mobile-first product. The browser's own menu still works.
- **iOS Firefox/Chrome/Edge** are *not* hidden: on iOS they are WebKit and their share sheet offers
  Add to Home Screen. The iOS branch covers them.
- **In-app browsers** are hidden on both platforms. No substitute copy; the popover is not an error
  surface.

### Snooze rules

- 30 days, one key: `mysenpai:install-snoozed-until` (ISO 8601). One install ask per month at most.
- Set on: native prompt `dismissed`; user close of the iOS dialog (Close, backdrop, or Escape).
- Not set on: seeing the row, opening the popover, prompt failure, route change, or unmount.
- No banner, toast, badge, or dot on return. The browser's own menu is always a path, so the app
  can afford to stay quiet.
- If localStorage is unavailable, no snooze and no error; the row may reappear. Never gate the UI
  on storage.

### Installed

The row disappears. There is no "Installed" row, badge, or toast. The browser's own install
confirmation is the confirmation. Do not reserve a phantom row: the popover is an overlay, so its
height change cannot move the page; close it on success so the removal is never visible. Do not
persist an installed flag; `isAppWindow()` and the event are the truth, and an uninstall must be
able to bring the row back.

## Anatomy and copy

### Row

- Full-width `<button type="button">`, above **Sign out**, one `1px --line` hairline above the
  action group.
- `min-height: 44px`; padding `10px 11px`; `border-radius: 13px`; label `0.82rem/750` (the
  existing popover row size) in `--ink`; icon 16px, `aria-hidden`, in `--muted`.
- Icon: Lucide `Download` on Chromium; Lucide `Share` on iOS. No arrow: the row opens a
  prompt/dialog, it does not navigate. On iOS the row has `aria-haspopup="dialog"`; on Chromium it
  does not.
- No fill, border, shadow, chip, badge, or uppercase eyebrow. Hover `rgba(31,92,77,.07)` only
  under `@media (hover: hover)` (the prototype's ghost hover; a tint of jade, not a new hue). Focus:
  3px `rgba(182,74,53,.62)`, 2px offset, 6px radius.
- Give **Sign out** the same 44px min-height while here; its current target is below the minimum.
- Popover: keep 280px width and 18px radius; add `max-height: calc(100dvh - 96px)` and
  `overflow-y: auto` for 200% text. The row does not change the header.
- Semantics: change the popover from `role="menu"` to a non-modal `role="dialog"` with
  `aria-label="Account"`, and use ordinary buttons. With two actions, a half-implemented menu
  without arrow keys is worse than a dialog that already behaves like one. Update the trigger to
  `aria-haspopup="dialog"` and `aria-label="Account for Aryan"`.

### Dialog (iOS)

- Reuse the existing Modal behavior: bottom-anchored at ≤620px, centered above; the backdrop is
  the existing modal dim.
- Lamp & Leaf surface: `--paper-raised`, 22px radius, 1px `--line`, `--shadow-card` on the
  centered desktop version and no shadow on the bottom sheet. No drag handle: the sheet does not
  drag. Do not reuse the legacy `--shadow-lg`.
- One visible close control: a full-width ghost **Close** in the footer; no header X. The footer
  has `padding-bottom: calc(16px + env(safe-area-inset-bottom))`.
- Title serif at the existing Modal h2 size (no new size); body 16px `--ink-soft`; steps 16px
  `--ink-soft`; note 13px `--ink-soft`, not `--muted` (`--muted` is about 4.1:1 on
  `--paper-raised`, below the body floor). Step numbers tabular, `--ink-soft`; no cards, chips,
  or step icons.
- Motion: 300ms `cubic-bezier(.22,1,.36,1)` rise, 200ms backdrop fade. Reduced motion: 120ms
  opacity only, no translate.
- Focus: on open, focus the dialog panel (`tabIndex={-1}`, `role="dialog"`,
  `aria-modal="true"`, `aria-labelledby` the title) so the title and steps are announced; Tab
  moves to Close and is trapped inside; Escape closes; focus returns to the profile button. The
  popover leaves focus on the trigger; Tab enters it; Escape closes it.
- No gold in the install UI. The row is ink/muted, the Close is jade, the focus ring is stamp.
  Gold stays reserved for the page's primary action.

### Copy

| Element | Exact text |
| --- | --- |
| Row, Chromium | `Install app` |
| Row, iOS/iPadOS | `Add to Home Screen` |
| Dialog title | `Add MySenpai to your Home Screen` |
| Dialog lead | `It opens without the browser bar.` |
| Step 1 | `Tap the Share button.` |
| Step 2 | `Choose Add to Home Screen.` |
| Step 3 | `Tap Add.` |
| iOS note | `You'll sign in again in the installed app.` |
| Dialog button | `Close` |
| Prompt failure toast | `Could not open the install dialog. Try again.` |

- Sentence case. `Home Screen` is Apple's command name, not an eyebrow. No "our app", "Get the
  app", "Maybe later", "Got it", "Enjoy", exclamation, emoji, or `Sparkles`.
- Do not render a gold **Install** button on iOS. The action is in the OS share sheet; a fake app
  button would be a dead end. The dialog's only action is **Close**, a ghost, so gold stays
  reserved for the page's primary action.
- The sign-in note is iOS-only. On Chromium the installed app shares the browser profile's
  storage; the note would be false.

## Sketches

### 390px

```
Header (unchanged; no install control)
┌────────────────────────────────────────────────┐
│ [mark] MySenpai          [ Home ]      (A) v   │
└────────────────────────────────────────────────┘

Account popover (right-aligned, 280px, 18px radius)
                      ┌──────────────────────────┐
                      │ (A)  Aryan               │
                      │      aryan@mysenpai.app  │
                      ├──────────────────────────┤
                      │ [240 XP] [3 day streak]  │
                      │ [Class 7]                │
                      │ [Student account]        │
                      ├──────────────────────────┤
                      │ [Download]  Install app  │  44px, 13px radius
                      │ [LogOut]    Sign out     │  44px, coral
                      └──────────────────────────┘
```

iOS dialog (bottom sheet, 22px radius, paper-raised):

```
┌──────────────────────────────────────────────┐
│  Add MySenpai to your Home Screen            │  serif, dialog-title size
│                                              │
│  It opens without the browser bar.           │  16px, --ink-soft
│                                              │
│  1. Tap the Share button.                    │
│  2. Choose Add to Home Screen.               │
│  3. Tap Add.                                 │
│                                              │
│  You'll sign in again in the installed app.  │  13px, --ink-soft
│                                              │
│  [                 Close                  ]  │  ghost, 44px
└──────────────────────────────────────────────┘
```

### 320px

```
Header (unchanged; no install control)
┌──────────────────────────────────┐
│ [mark] MySenpai   [Home]  (A) v  │
└──────────────────────────────────┘

      ┌──────────────────────────┐  280px, right edge 14px
      │ (A)  Aryan               │  left edge 26px
      │      aryan@mysenpai.app  │
      ├──────────────────────────┤
      │ [240 XP] [3 day streak]  │
      │ [Class 7]                │
      │ [Student account]        │
      ├──────────────────────────┤
      │ [Download]  Install app  │
      │ [LogOut]    Sign out     │
      └──────────────────────────┘
```

iOS dialog at 320:

```
┌──────────────────────────────────┐
│ Add MySenpai to your             │
│ Home Screen                      │
│                                  │
│ It opens without the browser     │
│ bar.                             │
│                                  │
│ 1. Tap the Share button.         │
│ 2. Choose Add to Home Screen.    │
│ 3. Tap Add.                      │
│                                  │
│ You'll sign in again in the      │
│ installed app.                   │
│                                  │
│ [            Close             ] │
└──────────────────────────────────┘
```

### After install (390)

```
                      ┌──────────────────────────┐
                      │ (A)  Aryan               │
                      │      aryan@mysenpai.app  │
                      ├──────────────────────────┤
                      │ [240 XP] [3 day streak]  │
                      │ [Class 7]                │
                      │ [Student account]        │
                      ├──────────────────────────┤
                      │ [LogOut]    Sign out     │
                      └──────────────────────────┘
```

No "Installed" row. The popover is shorter; the page does not move. The browser's confirmation
was the confirmation.

### Focus and reduced motion

```
Row focus:        3px stamp ring, 2px outside, 6px radius.
Popover open:     focus stays on the avatar trigger; Tab enters the popover.
Dialog open:      focus moves to the panel; title announced; Tab -> Close;
                  Tab stays inside; Escape closes; focus returns to the avatar.
Reduced motion:   dialog 120ms opacity only, no translateY; backdrop 120ms.
                  The row has no animation.
```

### Desktop

- 1440: same popover row under the avatar; Chromium opens the native install dialog.
- Non-Chromium desktop: no row. macOS Safari's Add to Dock is browser-owned; the app does not
  teach a second instruction variant.
- iPad >620px: the same dialog, centered, 400px max width; no bottom anchoring.

## Measurement

There is no analytics layer, and this change does not add one. No beacon, no third-party SDK, no
API call. The browser owns install success; the app cannot observe it reliably beyond
`appinstalled`.

Persisted state is one key: `mysenpai:install-snoozed-until`. That is behavior, not telemetry.

For QA and review, log to the console only in development (`import.meta.env.DEV`):

| Event | Properties |
| --- | --- |
| `install.entry_shown` | `platform`, `form`, `page` |
| `install.entry_clicked` | `platform`, `form` |
| `install.prompt_shown` | `platform: 'chromium'` |
| `install.prompt_accepted` | — |
| `install.prompt_dismissed` | — |
| `install.prompt_failed` | `message` |
| `install.sheet_opened` | — |
| `install.sheet_closed` | `via: 'button', 'backdrop', or 'escape'` |
| `install.appinstalled` | — |
| `install.suppressed` | `reason: 'standalone', 'snoozed', 'in_app', 'unsupported', or 'no_event'` |

`platform`: `chromium` or `ios`. `form`: `mobile`, `tablet`, or `desktop`. `page`: `home`,
`studio`, `report`, or `other`. No name, email, user id, token, or URL. Do not ship a local event
log; it would be write-only code. If product later wants a funnel, that is a separate analytics
decision.

## Acceptance criteria

- [ ] **One surface.** The only install control is the account-popover row. `rg -n "Install app|Add to Home Screen" app/src` finds only the install component and its copy; no header button, home/studio card, login link, banner, badge, or toast on success.
- [ ] **Absent when standalone.** In DevTools → Rendering → `display-mode: standalone` (or after
      Add to Home Screen on iPhone / install on Android), the account popover has no install row,
      no "Installed" text, and the header height is unchanged.
- [ ] **Chromium available.** Fresh profile over HTTPS/localhost; after `beforeinstallprompt`, the
      row reads `Install app`. Clicking it opens the native dialog in the same gesture. Accept →
      row gone, no toast. Dismiss → row gone, `mysenpai:install-snoozed-until` set; reload → still
      gone.
- [ ] **iOS.** Safari, Chrome, Edge, Firefox on iOS: row reads `Add to Home Screen`; the dialog's
      three steps match the current share sheet; Close snoozes 30 days; Add to Home Screen → cold
      launch → no row (standalone).
- [ ] **Unsupported.** Firefox desktop/Android, desktop Safari, and an in-app browser
      (Instagram/WhatsApp) show no row and log no error. No substitute copy.
- [ ] **Offline.** With DevTools offline, the iOS dialog still opens; Chromium with a stale saved
      event shows the failure toast and no crash. The install component makes no API request.
- [ ] **320 and 200%.** At 320×568 there is no horizontal scroll (`document.documentElement.scrollWidth === 320`); the popover is 280px with 14px right / 26px left; the row is ≥44px; the dialog fits or scrolls; at 200% text nothing is clipped and Close is reachable.
- [ ] **No layout shift.** Performance panel on `/` while the row appears and disappears: CLS 0.
      The popover's height changes only; the header and page do not move.
- [ ] **Keyboard and focus.** Tab reaches the avatar, Enter opens the popover, Tab reaches
      Install, Enter opens the dialog; focus moves into the dialog, Tab is trapped, Escape closes,
      focus returns to the avatar. The 3px stamp ring is visible on the row and Close.
- [ ] **Reduced motion.** The dialog has no `translateY`; it uses a 120ms opacity fade; the
      backdrop fades in 120ms; the row has no animation.
- [ ] **Tokens.** `--paper-raised`, `--ink`, `--ink-soft`, `--jade`, `--line`, `--stamp` focus
      ring; row radius 13px, dialog 22px, popover 18px; no raw hex, new hue, new radius, new
      shadow, or gradient. `node .opencode/skills/interface-craft/scripts/audit-ui.mjs` → 0 hard
      bans, 0 un-authored tells; `cd app && npm run build` passes.
- [ ] **Copy.** Exactly the strings above; sentence case; no emoji, `Sparkles`, exclamation, "our
      app", "Get the app", "Maybe later", or "Got it".
- [ ] **One action in the dialog.** Only Close; no fake gold Install button on iOS; no second
      primary action.
- [ ] **Snooze.** 30 days; one ISO key; no banner/toast/badge on return; the row can return only
      after the date and only if the platform condition still holds.
- [ ] **Role parity.** `/teacher` uses the same row and copy; no teacher-specific install surface.
- [ ] **Immersive pages.** `/recite/:id` and `/learn/:id` have no header and therefore no install
      row; this is expected, not a missing state.

## Prerequisites and boundaries

The design depends on the PWA work in `notes/pwa-research.md`: `manifest.webmanifest` with 192/512
+ maskable icons, `apple-touch-icon`, a real service worker, the pre-mount `beforeinstallprompt`
capture, and the `appinstalled` handler. Without the manifest and worker, Chromium never fires the
event and the row correctly stays hidden; iOS Add to Home Screen still works. No backend change.

Do not add: a header install button; a home/studio install card or banner; a login-page install
link; a disabled "Install" state; an "Installed" row; a success toast; a persisted installed flag;
`getInstalledRelatedApps()`; a new hue, radius, shadow, or gradient; a fake iOS Install button;
analytics.

`docs/research/ui-direction.md` is not present in this worktree; I used the enforcement layer
(`references/mysenpai.md`) and the prototype (`app/public/design/`). If the direction has an
install section, reconcile it before implementation.
