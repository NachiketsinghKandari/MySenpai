# MySenpai mobile audit

> Historical record — 5 Dec 2026. A snapshot of defects from before the deck and modal fixes landed; line numbers and the blocker list no longer describe the tree. Current UI rules: `.opencode/skills/interface-craft/SKILL.md`.

Read-only audit of the routes reachable from `app/src/App.tsx`, plus `AppChrome`, the shared
`Modal`, `ProfileModal`, `TeacherModals`, `styles.css`, `learn.css`, and `index.html`.
Reference viewports: **390×844**, stress **320×700** and **320×568**.

This is a static audit: CSS, JSX, and cascade arithmetic. The dev server was not run, so there are no
rendered screenshots. Line numbers are from the current tree (5 Dec 2026). `ProfileModal.tsx` and
`TeacherModals.tsx` are **not reachable from App.tsx** today; they are included because they share
the live `Modal` and are one import away from returning.

## Verdict

The reading surface (`LearnPage`) and the stacked teacher roster are the strongest mobile work.
The core recitation flow is the weakest: it is still the legacy scrolling conversation page, not the
one-card deck the design contract calls for. Forms, modals, and compact controls systematically miss
the 44px target and the 16px input floor. Upload's only gold action sits at or below the 390px fold.

**4 blockers, 20 should-fix, 16 polish.**

---

## Blockers

### M1 — Recitation is a scrolling page, not a fixed deck
**Where:** `app/src/pages/RecitePage.tsx:1915-2205` (live shell), `1916-1938` (topbar),
`1962-1983` (progress), `1985-2144` (card), `2146-2172` (conversation), `2175-2205` (side cards);
`app/src/styles.css:8031-8053` (`100vh`, layout), `8133-8155` (conversation scroll).

**Phone failure:** At 390 the topbar, progress rail, speaker row, prompt, 100px mic orb, voice copy,
"Type instead", the conversation scroll box, and two side cards form a multi-screen page. At 320×568
the mic/type controls and the next action require scrolling, and the page has no `--app-height`,
`100dvh`, `visualViewport`, safe-area padding, or docked mic. The contract requires no page scroll,
one card, and a visible mic dock. The end-session control is in a topbar that becomes static below
620px, so it is off-screen once the child scrolls.

**Smallest fix:** Ship the deck shell: `--app-height` from `visualViewport.height` with `100dvh`
fallback, `overflow:hidden`, a card stage with the next card peeking, and a bottom dock holding
Type / mic / Hint / Next above `env(safe-area-inset-bottom)`. Interim patch only: make the topbar
sticky at every width and dock a 56px mic/Next bar to the bottom while the conversation and side
cards move into sheets.

### M2 — Every non-auth form control is 13.4px, so iOS zooms the page
**Where:** `app/src/styles.css:4463-4467` (`.field input/select/textarea { font-size: 0.84rem; }`),
`app/src/styles.css:2856-2866` (global input min-height 42px).
Affects `UploadPage.tsx:182-190, 240-260, 267-272`, `TeacherStudioPage.tsx:343-375`,
`TeacherClassPage.tsx:515-593, 639-674`, `TeacherModals.tsx:65-91, 185-191, 329-342`.

**Phone failure:** 0.84rem = 13.44px. iOS Safari zooms the whole viewport when any of these receives
focus, then the sheet/page is magnified and the fixed footer can leave the screen. The auth card
escapes this only because `.auth-card .field input` sets 1rem (`styles.css:7704-7707`); selects in
Signup and every teacher/upload field still zoom.

**Smallest fix:** Set `.field input, .field select, .field textarea { font-size: 1rem; min-height: 48px; }`
and add `font-size:16px` to the global `input, select, textarea` rule. Do not solve it per page.

### M3 — The shared modal is not keyboard- or safe-area-safe on a phone
**Where:** `app/src/components/Modal.tsx:19-34` (only Escape + initial focus; no scroll lock, no
focus trap), `39-63` (backdrop, panel, footer); `app/src/styles.css:5898-5924` (centered panel,
`max-height: min(90vh, 780px)`), `5954-5961` (footer scrolls with panel), `7310-7338`
(`92vh`, bottom aligned, 38px close).

**Phone failure:** The teacher invite modal is taller than a 320×568 viewport; its "Done" footer and
the close X scroll out of view inside a 92vh sheet. Focusing the add-student email opens the keyboard
without the sheet resizing (no `dvh`, no `visualViewport`), so the input/footer can sit under the
keyboard. The page behind still scrolls (no body lock), and Tab can leave the dialog (no trap). This
hits the live end-practice, new-class, invite, and assignment dialogs.

**Smallest fix:** In `Modal.tsx`, portal to `document.body`, lock body scroll, trap Tab, restore focus,
and focus the heading or first field. At ≤620 render a bottom sheet with
`max-height: calc(100dvh - var(--safe-top) - 10px)`, `overscroll-behavior: contain`, a sticky
`.modal-head` and `.modal-footer`, a 44px close, and
`padding-bottom: calc(16px + env(safe-area-inset-bottom))`.

### M4 — Upload's only primary action is below the 390px fold
**Where:** `app/src/pages/UploadPage.tsx:135-154` (hero + long lead), `180-191` (9-row textarea),
`237-273` (two selects + chapter name), `281-294` (gold "Read questions");
`app/src/styles.css:4005-4025`, `4469-4472` (textarea min-height 230px), `4505-4508` (210px),
`7045-7053` (mobile h1), `7111-7115`.

**Phone failure:** Static arithmetic at 390: header/back ≈70px + two-line h1 ≈90 + five-line lead
≈95 + card padding/tabs ≈70 + 210px textarea + stacked fields ≈160 + button ≈54 + fine print ≈45
puts the CTA around 820–900px. At 320×568 the action is more than a screen away. The user must scroll
past the whole form before discovering the only gold button.
**Smallest fix:** Cut the lead to one sentence, reduce the textarea to 7 rows / `min-height:140px`,
put Class/Subject in one compact row above the material field, and make "Read questions" a sticky
bottom action at ≤620. Keep the fine print above the sticky bar, not after it.

---

## Should-fix

### M5 — Home hides today's assignment behind a full illustration and repeats the CTA
**Where:** `app/src/pages/StudentHomePage.tsx:140-149` (hero gold CTA), `163-179` (Tara stage/bubble),
`181-226` (three stat cards), `230-255` (assignment card with a second gold CTA), `281-303`
(chapter rows with a third Start); `app/src/styles.css:944-997` (hero + 360px illustration),
`1114-1169` (3-up stats), `6381-6411` (mobile still 100px avatar + bubble).

**Phone failure:** The child's assigned chapter, due date, and instructions start below the stats and
the illustration; at 390 the assignment CTA is at or under the 844 fold. "Start practice" then
appears in the hero, in the assignment card, and as "Start" in each chapter row. That is three
competing gold/secondary starts for one job, and the stats strip is a contract removal.
**Smallest fix:** Remove the hero CTA and the stats strip on mobile. Put the assignment card directly
under the greeting, with the single gold "Start: Question 1 of 6". Move the Tara bubble below the
assignment or drop it entirely; keep "Read answers" as the quiet secondary.

### M6 — Navigation targets are 21–39px high
**Where:** `app/src/styles.css:278-289` (`.back-link` 4px padding ≈29px), `295-302` (`.text-link`
≈21px), `618-627` and `6353-6356` (`.nav-link` ≈31–34px), `664-673` and `6366-6370`
(`.profile-button` 44 desktop, 39 mobile), `759-772` (`.account-signout` ≈39px).

Used as the only way back on `TeacherClassPage.tsx:254`, `TeacherStudentPage.tsx:57-67`,
`TeacherSessionPage.tsx:103-107`, `SessionReportPage.tsx:135-137`, `UploadPage.tsx:131`,
`LearnPage.tsx:179-181`, and for "All students"/"Open class"/"Read answers".
**Phone failure:** The back affordance is the smallest thing on the page at exactly the moment a
thumb needs it. On a 320 screen it competes with the title and is easy to miss.
**Smallest fix:** Give `.back-link`, `.text-link`, `.nav-link` and `.profile-button` `min-height:44px`
and horizontal padding; use a negative inline margin where the visual alignment must stay. Bump the
mobile profile button back to 44.

### M7 — Compact controls sit at 20–40px
**Where:** `app/src/styles.css:425-429` (`.button-small` 37), `435-445` (`.icon-button` 38),
`6236-6245` (`.toast-close` 20), `8600-8610` (`.summary-listen-play` 40),
`9090-9102` (`.studio-join-code` ≈34), `9543-9552` (`.studio-speed-button`/`.studio-segment` ≈33),
`4272-4275` (photo remove 26).
Used by "New class", "Add a chapter", "Invite students", "Set an assignment", "Practise anyway",
chapter Start, modal close, recording play, join code, speed, and photo delete.

**Phone failure:** Three 33px speed buttons in a row, a 37px Remove beside Keep, a 26px delete on a
photo chip, and a 20px toast close are all below the 44px contract. They are also close together.
**Smallest fix:** Add a global `--tap:44px`; set `min-height:44px` on `.button-small`,
`.icon-button`, `.studio-join-code`, `.studio-speed-button`, `.summary-listen-play`, and give
`.toast-close`/photo delete a 44px hit area with the icon visually smaller inside. Increase gaps to
8px minimum.

### M8 — No safe-area handling and `100vh` in the shell
**Where:** `app/index.html:7` (no `viewport-fit=cover`); `app/src/styles.css:152-156`
(`.app-shell` 100vh), `7580-7585` (`.auth-page` 100vh), `8031-8037` (`recite` 100vh),
`6192-6201` and `7357-7361` (fixed toast, bottom 10/18), `8252-8268` (fixed summary toast bottom 22),
`5898-5905` (modal backdrop padding).

**Phone failure:** The home indicator and notch are not accounted for. A fixed toast or summary pill
can sit under the home bar; a bottom sheet's footer can be clipped; `100vh` changes height as Safari's
address bar collapses, causing jumps on the auth and recitation pages.
**Smallest fix:** Add `viewport-fit=cover` to the viewport meta; define
`--safe-top: env(safe-area-inset-top, 0px)` and `--safe-bottom: env(safe-area-inset-bottom, 0px)`;
use `min-height:100dvh` with a `100vh` fallback; add safe-area padding to the header, modal footer,
toast stack, and any fixed bottom action.

### M9 — The mobile shell loses navigation
**Where:** `app/src/components/AppChrome.tsx:44-75` (one nav item: Home or Studio);
`app/src/styles.css:6576-6583` (header becomes static below 620), `540-548` (sticky only above 620);
`app/src/pages/TeacherSessionPage.tsx:103-107`, `TeacherStudentPage.tsx:57-67`,
`TeacherClassPage.tsx:254` (back links only).

**Phone failure:** Teacher pages have no persistent route to Studio, a class, or Upload. From a
session review, the only path is the 29px back link, twice, then Studio. On any long home or studio
page the header scrolls away, so account/sign-out is unreachable without returning to the top.
At 320 the header fits, but it carries no useful teacher navigation.
**Smallest fix:** Keep a compact sticky app bar at every width (brand mark, current section,
account) and add one teacher-only destination pair — Studio / Add chapter — either as a compact
bottom rail or a sticky breadcrumb row. Do not add a five-tab bar or a hamburger for one item.

### M10 — Login at 390 has no headline or proposition
**Where:** `app/src/styles.css:8715-8730` (at ≤980 the eyebrow, h1, and proof are `display:none`);
`app/src/pages/LoginPage.tsx:56-70` (the hidden content).

**Phone failure:** At the 390 reference the page is just brand + form. The contract's login job is
"get a returning student in one viewport, with the form visible," and its headline is "Say it out
loud." with one sentence. The form is visible, but the page has no authored voice and looks like a
generic auth template.
**Smallest fix:** Keep a 30–34px two-line headline and one sentence above the card at 390; hide only
the proof chips and illustration. At 320×568 the headline can collapse to one line or hide, but the
form must stay in view.

### M11 — Signup's Class select still zooms; the submit falls below 320×568
**Where:** `app/src/pages/SignupPage.tsx:126-155`; `app/src/styles.css:7704-7707` (only `input`
gets 1rem), `7734-7737` (select gets width only), `4463-4467` (13.4px select).

**Phone failure:** Choosing "Class 7" zooms iOS. At 320×568 the card is ≈660–690px tall; the gold
"Create account" sits at roughly 575px before browser chrome, so it is below the visible area. This
is a scroll, not a dead end, but the action is invisible at the stress width.
**Smallest fix:** Set the select to 16px, compress the brand/h2 margins on mobile, and keep the submit
visible by making the card a normal top-aligned flow at ≤560 (not vertically centered).

### M12 — Forms lack mobile keyboard and error semantics
**Where:** `LoginPage.tsx:87-106`, `SignupPage.tsx:90-124`, `JoinPage.tsx:91-105`,
`UploadPage.tsx:265-273`, `TeacherClassPage.tsx:584-594`; error markup at
`LoginPage.tsx:107-111`, `SignupPage.tsx:142-146`, `UploadPage.tsx:275-279`,
`TeacherClassPage.tsx:604-608, 677-681`.

**Phone failure:** Labels and autocomplete are mostly right, but no field sets `enterKeyHint`, no
error sets `aria-invalid` or `aria-describedby`, and the class code lacks `autoCorrect="off"`.
On a phone the keyboard's action key says Return instead of Next/Go, and a screen reader announces
the alert without tying it to the field that failed.
**Smallest fix:** Add `enterKeyHint="next"` through the form and `"go"` on the submit field,
`autoCorrect="off"` on the class code, `aria-invalid` on the failing input, and `aria-describedby`
pointing at the error id. Keep the error immediately before the submit.

### M13 — Recite setup's start action is below the 320×568 fold
**Where:** `app/src/pages/RecitePage.tsx:1844-1902`; `app/src/styles.css:7909-8000`
(setup hero, cards), `8785-8806` (≤700 stacking).

**Phone failure:** Back + mode switch (44px) + hero (eyebrow, long chapter title, summary, three meta
items) + start card (title, body, 54px button, fine print) exceeds 568px. At 390 it fits, at 320×568
"Start practice" is at or under the fold.
**Smallest fix:** Compress the setup into one screen: title and summary only, meta as one line,
start card with a 54px button immediately after, and the assignment note behind a details row.
Do not make the child scroll a second screen to begin.

### M14 — The end-practice dialog has no action-row styles
**Where:** `app/src/pages/RecitePage.tsx:2208-2222` uses `className="modal-actions"`;
`app/src/styles.css` has no `.modal-actions` rule (only `.modal-actions-row` at `10035`).

**Phone failure:** "Keep going" and "End and summary" are inline-flex siblings in a plain block:
no flex, no gap, no wrap, no full-width stacking. At 320 they touch or wrap unpredictably, and the
destructive end action is not visually separated from the safe one.
**Smallest fix:** Add `.modal-actions { display:flex; flex-wrap:wrap; gap:8px; justify-content:flex-end; margin-top:16px; }`
and at ≤620 `flex-direction:column-reverse; align-items:stretch;` so the safe action is closest to
the thumb and "End and summary" is full width below it.

### M15 — The recitation transcript is a scroll trap and the topbar scrolls away
**Where:** `app/src/pages/RecitePage.tsx:2146-2172`; `app/src/styles.css:8133-8155`
(`max-height:46vh`, `overflow-y:auto`), `6790-6795` (topbar static at ≤620).

**Phone failure:** The page scrolls, and inside it a 46vh transcript scrolls, with `tabIndex=0`.
When a child swipes to read the last turn, the page may not move; when the transcript auto-scrolls,
the mic jumps. The end control has already scrolled off.
**Smallest fix:** Make the transcript a sheet opened from the topbar; at minimum fold it by default on
mobile, remove the inner scroll, and make the topbar sticky while the card is active.

### M16 — The report has two gold primary actions
**Where:** `app/src/pages/SessionReportPage.tsx:185-199` ("Practise this next", gold) and
`353-359` ("Recite it again", gold); `app/src/styles.css:8705-8711`.

**Phone failure:** A child scrolling the report sees "Practise this next" and later "Recite it again"
as equally primary; both are the same destination (`/recite/:chapterId`). Two golds in one view
violates the contract and makes the next step ambiguous.
**Smallest fix:** Keep the next-step card's gold CTA. Make the bottom action a text link or remove it;
keep "Back to home" as the single secondary.

### M17 — The report's question-by-question area is a 58vh inner scroll
**Where:** `app/src/pages/SessionReportPage.tsx:288-351`; `app/src/styles.css:8498-8504`.

**Phone failure:** After expanding the details, the child scrolls a 58vh window inside the page. The
summary heading and chevron scroll away, so it is not obvious the list is a region, and the page
gesture stops at the inner edge.
**Smallest fix:** On mobile render all question accordions inline (one open at a time) and remove the
`max-height`/`overflow` from `.summary-question-scroll`. Keep the desktop scroll only above 720.

### M18 — Invite errors are far from the action that failed
**Where:** `app/src/pages/TeacherClassPage.tsx:552-579` (New link / New code / Revoke),
`604-608` (single error at the bottom, after the add-student form); modal body scrolls
(`styles.css:5950-5961`).

**Phone failure:** If "New link" fails, the error is rendered below the add-student form, often
outside the 320 sheet viewport. The teacher sees the button stop and no message.
**Smallest fix:** Show `inviteError` directly under `.modal-actions-row` (and under the add-student
submit for that form), focus it on change, and/or use the existing toast. Do not leave one error slot
at the bottom of a scrolling sheet.

### M19 — The assignment modal's no-chapter state is a dead end
**Where:** `app/src/pages/TeacherClassPage.tsx:637-654` (select shows "No chapter available"),
`625-632` (button disabled with no explanation).

**Phone failure:** A new teacher opens "Set an assignment", sees a disabled button, and has no path to
create the missing chapter from the sheet. On mobile the Upload destination is not in the header.
**Smallest fix:** When `chapters.length === 0 && !assignBusy`, replace the form with an empty state:
"No chapter yet." + a 44px link/button to `/teacher/upload`. Keep the footer "Cancel" only.

### M20 — Upload review's Start action is after the whole question list; zero questions still enables it
**Where:** `app/src/pages/UploadPage.tsx:356-365` (list), `373-386` (gold "Start reciting"),
`377` (disabled only on `!subjectId || importing`).

**Phone failure:** With six extracted questions, the only action is several screens below the review
header. On a phone, the teacher/student scans questions and then has to hunt for the action. If the
model returns zero questions, "0 questions found" is followed by an enabled gold button that creates
an empty chapter.
**Smallest fix:** Add a sticky bottom action bar in review mode with "Start reciting" and the count;
disable/hide it when `result.questions.length === 0` and show "No questions found. Try another page."

### M21 — Upload error and disabled states are detached from the control
**Where:** `app/src/pages/UploadPage.tsx:74` (`sourceReady` 20-char rule), `250-260` (subject
select, `disabled={!subjects.length}`), `275-279` (error at the bottom), `285` (Read button disabled),
`377` (Start disabled without reason).

**Phone failure:** If `homeRequest` fails, the Subject select stays "Loading subjects…" forever and
the error is below the chapter field, not beside the select. The gold Read button is disabled for
short text with no hint why. "Start reciting" can be disabled with no visible explanation.
**Smallest fix:** Put the subject error and a Retry beside the select; add a live hint under the
textarea ("Add at least 20 characters") tied with `aria-describedby`; when Start is disabled, say
"Choose a subject to continue" next to it.

### M22 — "Your chapters are being prepared" is a dead end
**Where:** `app/src/pages/StudentHomePage.tsx:103-114`.

**Phone failure:** A student with a class but no ready chapter gets a heading and a sentence, no
action and no refresh. On a phone there is no pull-to-refresh contract and the header is static.
**Smallest fix:** Add one action: "Check again" (re-run `homeRequest`) or "Add your own chapter"
(`/upload`). Use a real button, not a link plus a second CTA.

### M23 — Responsive design is a patch stack, not a mobile base
**Where:** `app/src/styles.css:6252, 6329, 6567, 7364, 8715, 8767, 8876, 9855`;
`app/src/learn.css:334, 347, 730`.

**Phone failure:** The base is desktop (two-column hero, 3-up stats, sticky header, 28px gutters,
desktop table), then patched at 980/820/720/620/560/520/420/390. 320 only changes the page gutter
from 14 to 12px (`styles.css:7365-7368`); there is no 320/360 layout decision. That is why the
320 stress cases are scroll-heavy rather than designed.
**Smallest fix:** Make the base single-column and 16px-gutter mobile, then add `min-width` breakpoints
at 560 and 720 for the two-column desk. Define `--gutter`, `--tap`, `--header-h` once; delete the
390-only padding patch after the base is correct. Keep a single 320 pass for type wrapping and
target size.

### M24 — 200% text clips on every highlighted heading
**Where:** `app/src/styles.css:250-253` (`.highlighter { white-space:nowrap }`); the only override is
`app/src/learn.css:378-382` for the recite setup hero. Other live uses:
`StudentHomePage.tsx:133-135`, `UploadPage.tsx:137-147`, `TeacherStudioPage.tsx:107-109`,
`SessionReportPage.tsx:144-157`.

**Phone failure:** At 200% text, "out loud.", "questions.", "said.", and "chapter." become 300–360px
wide and the nowrap span exceeds a 296px content box. `body { overflow-x:hidden }`
(`styles.css:41-44`) hides the clipped words instead of fixing them.
**Smallest fix:** Let `.highlighter` wrap (`white-space: normal`) at ≤560 for all headings, keep the
underline pseudo on the last line, and only nowrap short labels that are genuinely one word.

---

## Polish

### M25 — Dormant modals carry the same defects; delete or fix before re-routing
**Where:** `app/src/components/ProfileModal.tsx:49-59` (no-wrap profile hero), `61-125`
(switch target 43×25), `135-175` (inline reset); `app/src/styles.css:6122-6130`;
`app/src/components/TeacherModals.tsx:72, 192` (`autoFocus` in a bottom sheet), `93-97, 195-199,
344-354` (errors at the bottom).
**Phone failure:** If revived, the switch is below 44px, the profile heading can crowd the XP badge at
320, and autofocus opens the keyboard before the sheet settles. ProfileModal also says "Back to
Aarav's home" hard-coded (`ProfileModal.tsx:144`).
**Smallest fix:** Either remove both files until re-routed, or migrate them to the shared mobile
sheet, give the switch a 44px label box, and drop `autoFocus` on coarse pointers.

### M26 — The class card's footer cannot wrap at 200% text
**Where:** `app/src/styles.css:9081-9088` (`.studio-class-foot` no `flex-wrap`).
**Phone failure:** The join-code pill and "Open class" grow into each other at 200% zoom; the body
hides the overflow.
**Smallest fix:** Add `flex-wrap:wrap` and `row-gap:8px`; keep the join code first.

### M27 — `overflow-x:hidden` masks clipping, and long text has no wrap rule
**Where:** `app/src/styles.css:41-44`; `8676-8679` (`.summary-question-body h3`), `9722-9726`
(`.studio-turn-text`), `717-727` (account email).
**Phone failure:** Long chapter names, a student's unbroken answer, or a pasted URL can exceed the
line and be silently cut. The page never scrolls horizontally, so the bug is invisible in QA.
**Smallest fix:** After fixing the actual layouts, remove `overflow-x:hidden` (or keep only as a
last-resort guard) and add `overflow-wrap:anywhere` to long-text containers and headings.

### M28 — Meaningful type below the 11px floor
**Where:** `app/src/styles.css:4826-4830` (`.tiny-print` 10.88px), `4170-4176` (`.tab-limit`
9.76px), `1160-1164` and `6643-6649` (stat copy 10.4–11.7px), `6031-6040` (XP badge 10.56px).
**Phone failure:** Fine print and card facts become squint-readable at arm's length; at 320 the stat
copy wraps to three lines because it is both small and narrow.
**Smallest fix:** Raise meaningful copy to 11px minimum; remove the tab limit chip or turn it into
body copy. Do not shrink copy to make a card fit.

### M29 — Programmatic smooth scroll ignores reduced motion
**Where:** `app/src/lib/router.tsx:21` (`window.scrollTo({ behavior: 'smooth' })`).
**Phone failure:** The global reduced-motion rule (`styles.css:8899-8908`) cannot override a JS
`behavior:'smooth'`, so route changes still animate for a motion-sensitive user.
**Smallest fix:** Check `matchMedia('(prefers-reduced-motion: reduce)')` and use `behavior:'auto'` in
that case.

### M30 — Teacher folds put 46–55vh scroll areas inside a scrolling page
**Where:** `app/src/styles.css:9629-9639` (`studio-fold-scroll`, `studio-history-scroll`),
`9647-9653` (transcript), `9808-9817` (question turns); used by
`TeacherStudentPage.tsx:121-230`, `TeacherSessionPage.tsx:216-244, 261-297, 337-400`.
**Phone failure:** On a phone, opening "Session history" gives a short inner scroll window; the page
and the fold fight for the same gesture. The transcript is a second scroll region inside
"Full transcript".
**Smallest fix:** On mobile render fold bodies inline (no `max-height`) and keep the `details` as the
disclosure; only use the inner scroll on desktop where vertical space is constrained.

### M31 — Teacher review controls are 33px and packed
**Where:** `app/src/styles.css:9543-9552` (speed/segment buttons), `9561-9565` (gap 6);
`TeacherSessionPage.tsx:152-186`.
**Phone failure:** "1× 1.5× 2×" are three 33px targets with 6px gaps; segment labels add more chips
below. Selecting playback speed is a precision tap.
**Smallest fix:** Make the group a 44px segmented control with 8px gaps, or a native select for speed
on mobile.

### M32 — The config notice and header both stick to `top:0`
**Where:** `app/src/styles.css:160-173` (`.config-notice` sticky, z60), `540-544` (`.site-header`
sticky, z50); `App.tsx:181-183` places the notice before the shell.
**Phone failure:** On a misconfigured deploy the notice can be 2–3 lines at 320 and overlaps the
header's top; the header content is hidden under it.
**Smallest fix:** Put the notice inside the app shell above the header and make it non-sticky, or
offset the header by the notice height via a CSS variable.

### M33 — The account popover declares a menu but has no menu keyboard model
**Where:** `app/src/components/AppChrome.tsx:96-130` (`role="menu"`, one `menuitem`, no arrow keys,
no focus move, no `aria-controls`); `styles.css:690-701` (280px popover).
**Phone failure:** Touch works; VoiceOver/keyboard users hear "menu" but cannot navigate it as one,
and opening it leaves focus on the trigger. It also has no safe-area padding if it ever anchors low.
**Smallest fix:** Either remove `role="menu"` and treat it as a disclosure with a normal focus order,
or implement roving focus on open and Escape-to-close. Move focus to the first item.

### M34 — Photo chips have a 26px delete target
**Where:** `app/src/pages/UploadPage.tsx:217-233`; `app/src/styles.css:4233-4275`
(`.photo-chip .icon-button` 26×26).
**Phone failure:** Deleting a photo requires hitting a 26px trash icon next to a long filename; a
miss selects the chip instead.
**Smallest fix:** Give the delete control 44×44 (visually 18–20px icon) and let the chip grow; keep
the filename truncation.

### M35 — Upload puts Class/Subject after the material field
**Where:** `app/src/pages/UploadPage.tsx:179-263` (textarea, then Class/Subject, then Chapter name),
`321-347` (same order in review).
**Phone failure:** On a phone the child writes/pastes the material, then scrolls past 210px to choose
Class/Subject, then scrolls again to submit. The metadata interrupts the primary path.
**Smallest fix:** Put Class/Subject above the textarea (or in the sticky action bar), then title,
then material, then the action. Keep the desktop order if preferred, but reorder at ≤620.

### M36 — Recite readback type is 26–38px on a 296px card
**Where:** `app/src/learn.css:556-566` (`.sayback-text`), `389-411` (`.answer-reveal-text`);
`app/src/components/Readback.tsx:139-160`, `AnswerReveal.tsx:29-36`.
**Phone failure:** A full-sentence model answer becomes 12–16 lines at 26px in a narrow card; the
"Say it again"/Next actions fall below the viewport, and the user scrolls a reading card instead of
answering it.
**Smallest fix:** At ≤390 use 22–24px for the answer text and allow the card body to scroll inside the
deck, keeping the action row fixed.

### M37 — TeacherStudio's empty students state has no action
**Where:** `app/src/pages/TeacherStudioPage.tsx:249-258`.
**Phone failure:** "No student has joined a class yet. Share a join code" names the code but the
nearest code is in a class sheet above; at 320 the teacher has to scroll back up and infer the action.
**Smallest fix:** Add one 44px "Open a class" link to the first class, or move the join code into the
empty state. Do not add a second gold action.

### M38 — Centered empty/error pages are top-heavy at 320×568
**Where:** `app/src/styles.css:190-211` (`narrow-page`, `centered-empty` `padding-top:80px`),
`App.tsx:36-49` (NotFound), `StudioBits.tsx:28-39`, `StudentHomePage.tsx:50-62`,
`SessionReportPage.tsx:77-90`.
**Phone failure:** The 38px illustration + 80px top padding + h1 + message + button can put the only
action near or under the 568 fold on a small phone.
**Smallest fix:** Reduce `centered-empty` top padding to 40px at ≤620, size the illustration 28–30px,
and keep the button within the first screen.

### M39 — The login/signup pages use `place-items:center` on an overflow card
**Where:** `app/src/styles.css:7677-7683` (`.auth-panel` grid center), `7580-7585` (`100vh`),
`7685-7692` (card), `8780-8783` (mobile padding).
**Phone failure:** When the card is taller than the visual viewport (Signup at 320×568, or any auth
page with the keyboard open), centering makes the top of the card depend on the viewport height; the
brand can be clipped and the focus jump is larger. It also amplifies the `100vh` address-bar jump.
**Smallest fix:** On mobile use `align-content:start` with 16px top padding and normal document flow;
keep centering for tall viewports only.

### M40 — The modal backdrop blur is expensive on low-end phones
**Where:** `app/src/styles.css:5898-5908` (`backdrop-filter: blur(5px)` full-screen),
`540-547` (header blur 18px).
**Phone failure:** A full-screen blur behind a sheet plus the sticky header blur can drop frames on
budget Android devices during scroll and keyboard open. The contract already prefers paper and a
hairline over glass.
**Smallest fix:** Replace the modal backdrop blur with a flat `rgba(20,37,33,.46)` scrim, and reduce
or remove the header blur at ≤620. Keep the paper color, no gradient.

---

## Page-by-page

| Page | Mobile state | Notes |
| --- | --- | --- |
| `LoginPage` | Fair | Form visible at 390 and 320; inputs 16px; 44px demo rows. Headline hidden at ≤980 (M10), no enter-key hint (M12), `100vh` (M8). |
| `SignupPage` | Fair | Inputs 16px; Class select 13.4px (M11); submit below 320×568; center-overflow (M39). |
| `JoinPage` | Good | Signed-in form is short; CTA visible; 44px buttons. Code field needs `autoCorrect="off"`/`enterKeyHint` (M12). |
| `StudentHomePage` | Poor vs contract | Hero CTA visible, but assignment below fold, 3 competing starts, stats strip, "safe place" card (M5, M22). |
| `LearnPage` | Good | 16px body, 44px hear target, mode row 44, stacks at 860; only back link is 29px (M6). |
| `RecitePage` | Blocker | Legacy scrolling page; no deck, no dock, static topbar (M1, M13-M15, M36). |
| `SessionReportPage` | Fair | Next-step CTA above fold; two golds (M16), 58vh inner scroll (M17), 40px play (M7). |
| `TeacherStudioPage` | Fair | Hero CTA 54, class cards stack at 720; no mobile nav (M9), 37px/34px controls (M7), modal (M3). |
| `TeacherClassPage` | Fair-good | Roster correctly becomes stacked cards at 720 (`9913-9945`); invite sheet too tall (M3, M18), assignment empty state (M19). |
| `TeacherStudentPage` | Good | Hero CTA full width; folds are 52px summaries; back/All students are 21–29px (M6), inner scroll (M30). |
| `TeacherSessionPage` | Fair | Native audio is 44px; speed 33px (M31); transcript nested scroll (M30); no persistent next action. |
| `UploadPage` | Blocker | CTA below fold (M4), review action below list (M20), detached errors (M21), photo delete 26px (M34). |
| `AppChrome` | Fair | Fits at 320 (brand + one nav + avatar), but static below 620, 39px profile, no teacher destinations (M9). |
| `Modal` | Blocker | Bottom sheet at ≤620 is the right instinct, but no lock/trap/dvh/sticky footer/44 close (M3). |
| `ProfileModal` | Dormant | Not imported; same Modal defects; 43×25 switch, hard-coded Aarav (M25). |
| `TeacherModals` | Dormant | Imported only by unreachable `TeacherOverviewPage`; same sheet defects, `autoFocus` (M25). |

## 320 overflow sweep

No hard horizontal overflow was found in the live 320 layouts at default text size. The risks are:

1. `body { overflow-x:hidden }` (`styles.css:44`) and `min-width:320px` (`43`) hide rather than fix
   overflow. At 200% text the nowrap highlighters and the stats strip exceed 296px (M24, M28).
2. `.studio-class-foot` has no `flex-wrap` (M26).
3. `.studio-class-list` uses `minmax(300px, 1fr)` (`9018`), but the ≤720 override at `9882` catches
   it; without that override it would overflow a 296px content box.
4. `.data`/answer text containers lack `overflow-wrap` (M27).
5. `.stats-strip` at 320 is two 144px cards with a 33px icon and 10.4px copy; the long class name in
   `.stat-wide` wraps, but the two top cards break words at 200% (M5/M28).

## Top five global changes

1. **Safe area + viewport + dynamic height.** `index.html:7` needs `viewport-fit=cover`; add
   `--safe-top/--safe-bottom`; replace shell `100vh` with `100dvh`; apply insets to the header,
   fixed toasts, modal footer, and bottom actions. This fixes M8 and half of M3/M1 in one pass.
2. **One 44px tap token and a 16px input rule.** `styles.css:4463` and `:root`; set inputs/selects/
   textareas to 16px/48px and all compact controls to 44px. This fixes M2, M6, M7, M34, and M31 at
   once without touching page markup.
3. **A real mobile sheet in `Modal.tsx`.** Portal, body lock, focus trap, 44px close, sticky head and
   footer, `max-height: calc(100dvh - safe areas)`, `overscroll-behavior: contain`. This fixes M3,
   M14, M18, and the dormant modals in M25.
4. **A single mobile shell.** Keep the header sticky and compact at every width (brand, current
   section, account) and add a teacher-only Studio/Add chapter destination pair. Delete the
   static-header patch at `6576`; this fixes M9 and makes deep teacher pages navigable.
5. **Mobile-first layout and overflow pass.** Make the base one column with 16px gutters, then add
   `min-width` breakpoints at 560/720; allow highlighters and long text to wrap; remove the
   `overflow-x:hidden` mask after the fixes; collapse the home hero/stats early. This is M23, M24,
   M27, and the structural half of M5.

## Do not change

- **Do not pill everything.** Buttons, inputs, and cards stay at 13px / 18–22px radii. 999px is for
  chips and the mic only (contract hard ban).
- **Do not add a five-tab bottom bar or a hamburger.** The student shell has one job; the teacher
  shell needs at most two real destinations. No new chrome "so it feels native."
- **Do not full-screen every modal or add a drag handle, sheet grabber, blur, or gradient.** A paper
  bottom sheet at 21px is enough. No glassmorphism.
- **Do not shrink type to fit 320.** Cut copy, stack fields, and let sections scroll. Never take
  meaningful copy below 11px or inputs below 16px.
- **Do not replace `100vh` with `100dvh` alone on the recitation deck.** The contract requires
  `--app-height` from `visualViewport.height`; otherwise the mic still jumps when the keyboard opens.
- **Do not turn the teacher roster into a horizontal table or card-in-card.** The current
  `display:block` stacked rows at `styles.css:9913-9945` are the right mobile pattern; keep them.
- **Do not add swipe-only navigation.** The Next/back action must remain a visible 44px control.
- **Do not introduce a new hue, gold decoration, or tinted mobile bar.** Gold remains the one primary
  action; jade is progress; vermilion is recording/error.

## What is already good

- `LearnPage` is the best mobile surface: 16px body, 44px "Hear answer", 44px mode switch, 18px
  sheets, 560/860 breakpoints, no horizontal overflow.
- `TeacherClassPage`'s roster is correctly transformed into stacked rows at ≤720, with labels for
  the date and progress cells (`styles.css:9913-9945`); this is the pattern to reuse, not a table
  scroll container.
- `TeacherStudentPage`/`TeacherSessionPage` use 52px `details` summaries and native `<audio
  controls>`; the disclosure pattern is thumb-friendly once the inner scrolls are removed.
- `UploadPage` uses a real `<button>` drop zone and a 44px source switch; the flow is sound, only the
  action placement and metadata order are wrong.
- Auth inputs already avoid iOS zoom because `.auth-card .field input` is 1rem; the fix is to extend
  that rule to selects and every other form.
- The focus ring is 3px vermilion at `styles.css:118-122`, matching the contract; keep it.

## QA checklist for the next pass

- 390×844: every primary action above the fold on Login, Home, Learn, Recite setup, Report, Upload,
  TeacherStudio, TeacherClass; screenshot.
- 320×700 and 320×568: same pages, no horizontal scroll, 44px targets, no clipped highlighter.
- Keyboard open on 390: modal input, upload textarea, signup select; footer and submit remain visible.
- 200% text: Home, Upload, Report, TeacherStudio, TeacherClass, TeacherSession; no clipped words.
- Reduced motion: route change, sheet, readback confetti, flame; no smooth scroll.
- Safe area / standalone: header, toast, sheet footer, mic dock; no content under the home bar.
- Muted: voice fallback still exposes Type/Hint/Next as visible buttons.
