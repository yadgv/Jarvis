---
type: note
tags: [architecture, phone, plan]
summary: "Chosen path: Siri Shortcut + home-screen web app (free, no Mac needed)."
updated: 2026-12-08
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
