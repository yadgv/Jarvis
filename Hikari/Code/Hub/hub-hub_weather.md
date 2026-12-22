---
type: code
tags: [code, hub]
summary: "Weather answers with no model: rain, coat, how cold, tonight, weekend, another city; also the week for the chat brain"
updated: 2026-12-22
path: hub/hub_weather.py
area: hub
aliases: [hub_weather.py]
---
# hub-hub_weather

`answer(t, home)` reads one Open-Meteo call (8 days, by the hour, kept 10 min). Not a plain weather question = None, and the chat brain gets `note()` with the same week. Called from `Hub._quick_look` ([[hub-nano_hub]]).
