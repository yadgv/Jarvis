---
type: code
area: hub
path: hub/alerts.py
summary: "What's wrong on the hub right now (mic off, errors) for the OLED alert screen and phone banner"
aliases: [alerts.py]
tags: [code, hub]
updated: 2026-12-05
---
# hub/alerts.py

Tiny thread-safe store: `set(key, text, ttl=None)`, `clear(key)`, `active()`/`texts()` (newest first, expired dropped), `newest_at()` (time a new alert last appeared; a repeat doesn't count).

Raised by [[hub-nano_hub]]: `mic` = "Mic off" (pure zeros, cleared when sound returns) or "Mic can't hear" (deaf turns, cleared when he hears real words), from [[mic_health]]; `error` (10 min) = free brains all failed, no internet, couldn't speak, or a crash in a turn.
Shown by [[hub-oled]] (alert screen) and the phone app's banner + Stats "Alert" tiles via `/live` ([[hub-phone_api]]). Tests: `tests/test_hub_alerts.py`.
