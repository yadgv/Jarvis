---
type: code
area: skills
path: skills/weather.py
summary: "Weather from Open-Meteo (free, no API key)"
aliases: [weather.py]
tags: [code, skills]
updated: 2026-12-21
---
# skills/weather.py

Weather from Open-Meteo (free, no API key).

## Public names
- `get_weather`

## Lines
96

Part of [[Skills]]

- Dec 21: forecast lines are named "Today (date)" / "Tomorrow (date)", and a turn that says "tomorrow" always fetches 2 days (Dec 20 log: days=1 read today as tomorrow).
