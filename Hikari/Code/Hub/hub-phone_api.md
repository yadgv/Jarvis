---
type: code
area: hub
path: hub/phone_api.py
summary: "Talk to Hikari from the iPhone: Siri Shortcut + home-screen web app, served by the hub on port 47332"
aliases: [phone_api.py]
tags: [code, hub, phone]
updated: 2026-12-26
---
# hub/phone_api.py

Talk to Hikari from the iPhone (Siri Shortcut or home-screen web app). The hub answers what it can and hands the rest to PC Hikari or the free brains.

## Routes (port 47332, `PHONE_PORT` overrides)
- `GET /` web app (`hub/phone_web/index.html`), `GET /manifest.json`, `GET /icon.svg`: no token
- `GET /ping` → `{"hikari": true}`
- `POST /ask {"text": ..}` → `{"reply": ..}`, header `Authorization: Bearer <PHONE_TOKEN>` (from a home-LAN address it also marks him home)
- `POST /presence {"state": "home"|"away"}` (same header): arrive/leave-home Shortcut automations → [[hub-phone_presence]]

Only private/loopback and Tailscale (100.64.0.0/10) addresses. Token: `PHONE_TOKEN` in keys.env, else made once and saved in `~/.jarvis-hub/phone_token` (printed in the log). Python 3.8, stdlib only.

## Web app (`hub/phone_web/`)
Orb (idle/listening/thinking/speaking), text box, hold-to-talk (webkitSpeechRecognition), speechSynthesis replies, chat history, token in localStorage (re-asks on 401). Safari needs HTTPS for the mic: `sudo tailscale serve --bg 47332`, then open `https://<nano>.<tailnet>.ts.net`. Guide: `hub/PHONE.md`.

## Public names
- `allowed_address`
- `load_token`
- `make_handler`
- `start`

Tests: `tests/test_phone_api.py`. Part of [[Room hub]], [[Phone app]]

Dec 2: `GET /stats?days=N` (same Bearer token) and `/stats.html` (Stats page, linked from the web app header).
Dec 2 (more stats): stats.html shows a Right now card (PC, uptime, temp, memory, disk, load, timers), more tiles (today, % free, avg/median speed, streak, tokens per request), tokens and speed by model, day of week, busiest day; refreshes every 60 s.
Dec 2 (live): `GET /live` (same token) returns `Hub.live()`; JSON replies send `Cache-Control: no-store`. stats.html polls /live every 3 s and /stats every 10 s, and reloads on pageshow/visibilitychange (iOS resumes home-screen apps without reloading). Shows 'Updated hh:mm:ss'.
Dec 2 (logo): PNG icons `icon-180.png`/`icon-512.png` (iOS ignores SVG touch icons) drawn like the PC orb (`install_app.make_icon`); web app orb + header logo use the PC orb colours. stats.html: 'Last updated … · hub <tag>' line at the bottom; a 404 on /live says the hub is running old code.
Dec 2 (PC orb): `orb.js` draws the PC's dot orb (gui.py `Orb.frame` ported to canvas, same colours/spin/swirl/ripple per state) inside `#orbWrap`; page background #0b0f14 like the PC; PNG icons are the dot sphere. `POST /pc-alive` (X-Hub-Token = pairing token) → `pc_alive(token, ip)`.
Dec 5: main page presence card (desk sensor, [[hub-presence]]) from /live `presence`; main page now polls /live every 3 s (was 15).
Dec 5 (widgets): main page has exactly three live widgets from /live every 3 s: YOU (at desk / in room / away + time, distance), PC (on/off, last seen), HUB (ok + uptime/temp, or alerts in red, or offline). They replace the alert banner and presence card.

Dec 7: `POST /pc-alive` body `{"woke": true}` = PC's wake claim; calls `pc_alive(token, ip, woke=True)`.
Dec 8: `GET /history?days=N&q=search&format=json|txt` (token) = chat history from [[hub-chat_log]]; txt is a download (Content-Disposition). Serves `/history.html`. `start(..., history=)`.
Dec 8: `/pc-alive` body may carry `news` (list), passed to `pc_alive(..., news=)`.

Camera (Dec 11): GET /camera/live.jpg + POST /camera/preview (phone token) for /camera.html; GET /camera/snap (pairing token) for the PC. See [[camera]].
Dec 11 later: GET /camera/stats (phone token; fps, size, device, backend, people/hand, counts, errors, Nano CPU/RAM) and more POST /camera/preview keys (camera, gesture, watch, sensitivity, reset). Camera page rebuilt (tiles, toggles, details). Shared `phone_web/app.css` (tokens, top bar, nav) used by history/stats/camera.
Dec 15: `GET /agency` + `POST /agency` (phone token) for the app's Actions sheet: `{"do": "cancel"|"send"|"undo", "id"}` or `{"level": 0-2}`, calls [[hub-agency]] `phone_view()` / `phone_action()`. `start(..., agency=)`. Serves `/sw.js` (offline app shell).
Dec 15 (camera): `GET /camera/photo` (full picture now, preview not needed, not kept on the hub) and `POST /camera/ask {"q"}` (picture read by [[hub-hub_vision]]). `start(..., camera_photo=, camera_ask=)`.
- Dec 15: serves `/tabs.js` (shared bottom tab bar for the app pages).
- `"PC POST /x"` routes: fn(pairing_token, body) for PC Hikari; `POST /projector` = projector/desk tools from the PC ([[hub-hub_projector]], Dec 16).
Dec 26: serves the Lock-in app at `/lockin/` (only files that exist) and `POST /lockin/sync`; `private=` hides its phrases from the log ([[hub-lockin]]).
