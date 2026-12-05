---
type: note
tags: [architecture, phone, plan]
summary: "Chosen path: Siri Shortcut + home-screen web app (free, no Mac needed)."
updated: 2026-12-05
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
