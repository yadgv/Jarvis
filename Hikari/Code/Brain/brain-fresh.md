---
type: code
tags: [code, brain]
summary: "Live-fact questions (prices, scores, 'current PM', 'latest') get a web search before the model answers"
updated: 2026-12-15
path: brain/fresh.py
area: brain
aliases: [fresh.py]
---
# brain/fresh.py

`needs_search()`: a question + a live word (latest, current, who won, price of, release date, 2025+...) and nothing personal or skill-covered (my/you/weather/news/stocks/calendar/this). [[brain-llm]] then runs `web_search` directly and adds `NOTE` (answer from results, not memory). Skips local model and answer cache. Logs `[fresh]`. Tests: tests/test_smarter_wave2.py.

Part of [[Brain MOC]]
