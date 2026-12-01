---
type: note
tags: [architecture, phone, plan]
summary: "Chosen path: Siri Shortcut + home-screen web app (free, no Mac needed)."
updated: 2026-12-01
---
# Phone app

Chosen path: Siri Shortcut + home-screen web app (free, no Mac needed).
- Step 1 done (PR #174): `hub/phone_api.py` on port 47332, `POST /ask` with Bearer token. Guide: `hub/PHONE.md`. LAN + Tailscale only.
- Step 2 next: web app (orb UI, push-to-talk, Approve/Deny, notifications) served by [[Room hub]].
- Telegram stays as backup.
