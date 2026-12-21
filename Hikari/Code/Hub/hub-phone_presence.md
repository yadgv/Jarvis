---
type: code
area: hub
path: hub/phone_presence.py
summary: "Is he home? From his iPhone: arrive/leave Shortcuts (POST /presence), home Wi-Fi ping/ARP, phone requests, 'I'm home'/'I'm leaving'"
aliases: [phone_presence.py]
tags: [code, hub, phone, presence]
updated: 2026-12-21
---
# hub/phone_presence.py

Home/away for the hub, from the phone he always carries (iPhone BLE can't be tracked: random addresses).

- Signals: Shortcuts automations `POST /presence {"state": "home"|"away"}` (main), `PHONE_IP`/`PHONE_MAC` checked every 60 s (ping, else a UDP nudge to port 5353 that wakes a sleeping iPhone, then `ip neigh` must say REACHABLE; DELAY/PROBE don't count). With `PHONE_MAC` set, the MAC finds the phone's current IP and an old IP held by another device doesn't count, a `/ask` from a home-LAN address (not Tailscale/loopback), the "home"/"leaving" routines.
- Unknown = home (hub answers as before). Wi-Fi silence = away only after `HUB_PHONE_AWAY_MIN` (90) and only if no Shortcut ever reported. After an explicit away, a Wi-Fi sighting counts only once the phone was gone 10 min (driveway).
- Hub use ([[hub-nano_hub]]): `gate()` → woken while out = hears one sentence silently, answers only "I'm home"; reminders go to Telegram while out; `note()` in the free-brain prompt; `status()` as `phone` in `/live`; arrivals/departures in the activity log ("update me"). `HUB_PHONE_GATE=0` turns the gate off.
- State file `~/.jarvis-hub/phone_presence.json`. Setup: `hub/PHONE.md` step 5.

Tests: `tests/test_phone_presence.py`. Part of [[Room hub]], [[Phone app]]

Dec 10: `seen_on_wifi` tracks `streak_since`; HOME_STREAK (20 min, `HUB_PHONE_HOME_MIN`) of sightings no more than STREAK_GAP (5 min) apart = home even if gap_ok is False. `on_wifi_lately()` lets [[hub-nano_hub]] `_gated` treat a wake as home when the phone is on Wi-Fi; else it says once an hour why it is quiet.

Dec 21: no PHONE_IP/MAC was set anywhere, so the app's phone field was blank. `phone_request` now saves the home-LAN address his phone app asked from as `learned_ip` (never a 10.42.x cable address); `check()` pings it when no keys are set, but a learned address only ever reports home (a sleeping iPhone skips pings). The AI Nano's probe sends it to the camera Nano (`phone_wifi` + `ip`).
