---
type: code
area: hub
path: hub/phone_presence.py
summary: "Is he home? From his iPhone: arrive/leave Shortcuts (POST /presence), home Wi-Fi ping/ARP, phone requests, 'I'm home'/'I'm leaving'"
aliases: [phone_presence.py]
tags: [code, hub, phone, presence]
updated: 2026-12-07
---
# hub/phone_presence.py

Home/away for the hub, from the phone he always carries (iPhone BLE can't be tracked: random addresses).

- Signals: Shortcuts automations `POST /presence {"state": "home"|"away"}` (main), `PHONE_IP`/`PHONE_MAC` pinged every 60 s (ping or `ip neigh` REACHABLE), a `/ask` from a home-LAN address (not Tailscale/loopback), the "home"/"leaving" routines.
- Unknown = home (hub answers as before). Wi-Fi silence = away only after `HUB_PHONE_AWAY_MIN` (90) and only if no Shortcut ever reported. After an explicit away, a Wi-Fi sighting counts only once the phone was gone 10 min (driveway).
- Hub use ([[hub-nano_hub]]): `gate()` → woken while out = hears one sentence silently, answers only "I'm home"; reminders go to Telegram while out; `note()` in the free-brain prompt; `status()` as `phone` in `/live`; arrivals/departures in the activity log ("update me"). `HUB_PHONE_GATE=0` turns the gate off.
- State file `~/.jarvis-hub/phone_presence.json`. Setup: `hub/PHONE.md` step 5.

Tests: `tests/test_phone_presence.py`. Part of [[Room hub]], [[Phone app]]
