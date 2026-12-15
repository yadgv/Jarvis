---
type: code
tags: [code, hub, phone]
summary: "Real Web Push to the iPhone home-screen app: VAPID key, device list, Hub.ping pushes too (Telegram stays backup)"
updated: 2026-12-15
path: hub/web_push.py
area: hub
aliases: [web_push.py]
---
# hub-web_push

`hub/web_push.py`: `Push(folder, keys, log)`. VAPID key `~/.jarvis-hub/vapid_private.pem` (made once), devices `push_subs.json` (max 8; 404/410 = dropped). Uses `pywebpush<2.2` (py3.8; installed by install_nano.sh); without it `/push/key` says why.
- Routes ([[hub-phone_api]]): `GET /push/key`, `POST /push/subscribe|unsubscribe|test`.
- `Hub.ping` ([[hub-nano_hub]]) calls `send_soon` (background) before Telegram, so everything that went to Telegram (important email, reminders while out, alerts) also pops up on the phone.
- App: Settings > Notifications > turn on / test. iOS 16.4+, app opened from the Home Screen, HTTPS (tailscale serve). `sw.js` shows the push and opens its `url` on tap.
- `WEB_PUSH=0` turns it off; `WEB_PUSH_SUB` = VAPID contact (default the repo URL).
