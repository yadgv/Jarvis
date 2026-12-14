---
type: code
tags: [code, hub]
summary: "Hub self-check (power/INA3221, kernel under-voltage lines, temps, arecord mics, recent hearing journal lines) sent to the PC in the heartbeat"
updated: 2026-12-14
path: hub/health.py
area: hub
aliases: [health.py]
---
# hub-health

`hub/health.py`: `report()` returns a dict, cached 60 s, never raises. PC Hikari asks for it every 10 min (`room_hub.HEALTH_EVERY`) with `{"health": true}` on POST /pc-alive ([[hub-phone_api]]); the PC writes `memory/hub_health.json` and logs changed parts as `[hub health] ...` lines in jarvis.log, plus a `power warning` line when the kernel logged under-voltage/over-current/throttling in the last day.

Why: Claude can't SSH into the hub (no key on the PC, and it won't type the login password), so the log review reads the hub's state from the PC log instead.
