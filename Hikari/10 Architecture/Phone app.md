---
type: note
tags: [architecture, phone, plan]
summary: "Chosen path: Siri Shortcut + home-screen web app (free, no Mac needed)."
updated: 2026-12-26
---
# Phone app

Chosen path: Siri Shortcut + home-screen web app (free, no Mac needed).
- Step 1 done (PR #174): `hub/phone_api.py` on port 47332, `POST /ask` with Bearer token. Guide: `hub/PHONE.md`. LAN + Tailscale only.
- Step 2 done (PR #181, written by Gemini): web app in `hub/phone_web/` (orb, hold-to-talk, spoken replies, chat), served at `/` by [[hub-phone_api]]. HTTPS via `tailscale serve`, then Add to Home Screen.
- Dec 2: restyled in the Ultron/HUD look ([[theme]]): same orb as PC (`orb.js`), violet/black, new icon (re-add to Home Screen to see it). Then stripped down: no chat bubbles, cards, emoji or glows; gold only on the open mic button.
- Dec 5: red alert banner under the header (mic off, errors) from `/live` every 15 s; Stats "Right now" shows Alert tiles. See [[hub-alerts]].
- Next: Approve/Deny, notifications, PNG icon.
- Telegram stays as backup.
- Stats page (`/stats.html`): usage + live hub status; extended Dec 2.
- Dec 8 (ziad): redesign. Toned-down colors (neutral grey #0b0b0d/#26242b, soft lavender #9b8ac4 instead of bright violet; orb softened in `orb.js`), smaller scale. talk / history / stats switch on every page; home cards link to Stats (#desk, #hub); quick-question chips; chat on the phone kept in localStorage (last 60).
- Stats page: tabs Overview / Desk / Usage / Hub (swipe or tap, `#desk` deep-links), range today/7d/30d remembered; charts have y axis, gridline, dashed average, day labels, tap/drag to read a bar; up/down % vs the period before. Desk tab: today's 24 h timeline (tap a stretch), first sat, stretches, breaks, longest, stand-up nudge after 60 min, per-day and hour-of-day charts.
- History page (`/history.html`): hub chat history by day, search, range incl. all, tap to expand, download as .txt (iPhone share sheet -> Save to Files).
- Dec 15 (ziad): "hold to talk" button removed (useless; iOS web speech was flaky). Dictate with the keyboard mic instead. Added: Actions sheet (check-mark button with a count: queued emails with don't send / send now, last 2 days with undo, autonomy off / drafts only / act), Settings sheet (speak replies, haptics, message times, live cards, editable quick buttons, token, clear chat, hub version), quick-button row above the input, tap a reply to copy, retry on failed asks, 90 s timeout, `/?ask=...` deep link for Siri/Home Screen, Arabic replies spoken in Arabic, service worker `sw.js` (network first, cached shell when the hub is unreachable), manifest shortcuts. Web Push added in wave 2 ([[hub-web_push]]).
- Dec 15 camera page: photo button (full picture now, even with preview off; kept on the phone only, tap a thumbnail to save/share), what's this? / read it (free vision on the hub, works with the PC off), full screen with tap-to-zoom 2x + screen kept awake, break-nudge minutes (off/30/50/90), Recent list (words only). Home-screen badge = actions waiting (iOS needs notification permission for badges).
- Dec 15 wave 2: Scenes sheet (half-moon button; run built-ins + his own, add/delete; [[hub-scenes]]), `/?scene=movie` deep link + manifest shortcuts, Home Screen widget via Scriptable (`/hikari-widget.js`, [[hub-widget]]), `GET /widget` headline for Siri. Setup: `hub/PHONE.md` §6.
- Dec 15 wave 2b: real push notifications (Settings > Notifications > turn on, test). Needs install_nano.sh re-run once (pywebpush). Telegram still gets the same messages.
- Dec 15 wave 3 (ziad: top was cramped): bottom tab bar on every page (talk / history / stats / camera, `tabs.js`, talk tab shows the Actions count). Talk top = HIKARI + gold check (only when something waits) + `···` More sheet (Actions, Scenes, Timers, Pinned, Settings). Other pages: title + their own controls. Added: "now" line under the cards (next event from `/widget`, timer, music; tap = Timers), Timers sheet (live countdowns, 1-60 min presets, reminders, cancel all; ring on the hub speaker), Pinned replies (hold a reply 0.5 s; phone only, last 30), Stats Overview "Highlights" (plain-English: change vs before, peak hour, busiest weekday/day, top skill, most asked, free %, streak, desk bests).
- Dec 16 wave 4: Lights sheet in More (on/off, 25/50/100%, colours, off in 15/30/60 min or at a time; [[hub-later]]), x to cancel one timer (`POST /timers`), reminder 'at a time…'. Shell cache v4.
- Dec 26: the Lock-in app (ziad's own daily app) lives at `/lockin/` on the same address, with its own icon and offline copy ([[hub-lockin]]).
