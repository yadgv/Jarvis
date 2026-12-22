---
type: code
tags: [code, hub, phone]
summary: "GET /widget: tiny status (headline, next event, timer, alert, actions waiting, you/pc/hub) for a Scriptable Home Screen widget or a Siri Shortcut"
updated: 2026-12-22
path: hub/widget.py
area: hub
aliases: [widget.py]
---
# hub-widget

`hub/widget.py`: `summary(live, events, waiting)` from `Hub.live()`, the planner's cached events (no network) and the Actions count. `headline` = alert > timer > next event > "All quiet", plus "· N waiting".
A web app can't add a Home Screen widget, so `hub/phone_web/hikari-widget.js` (served at `/hikari-widget.js`) is a script for the free Scriptable app; setup in `hub/PHONE.md` §6. Wired in `Hub.widget` ([[hub-nano_hub]]).
