---
type: code
area: root
path: stats_log.py
summary: "One line per request (device, model, tokens, time) for the Stats page; shared by PC and hub"
aliases: [stats_log.py]
tags: [code, root]
updated: 2026-12-08
---
# stats_log.py

One JSON line per answered request: `t`, `dev` (pc/hub/telegram), `q`, `models` {name: [in, out]}, `ms`, `nomodel`. Keeps the newest 3000. `summarize()` gives totals, tokens per day (Claude separate), model mix, devices, hour of day, FAQ (repeats by key words), slowest. Python 3.8, stdlib (runs on the Nano).
PC writes `memory/requests.jsonl` via [[brain-usage]] (`begin`/`end` around `llm.think_stream`); hub writes `~/.jarvis-hub/requests.jsonl` for what it answered itself. Shown at `/stats.html` in the phone web app ([[hub-phone_api]]).
Dec 2 (more stats): `summarize(now=)` also gives `today`, `free_pct`, `claude_requests`, `avg_ms`/`median_ms`, `tokens_per_request`, `streak`, `active_days`, `busiest_day`, `model_tokens`, `model_speed`, `weekdays`.
Dec 3 (C3/C4): lines may carry `st` {stt, think, voice, reply: ms} (`gaps(marks)`; reply = end of his speech → first audio) and `tools` [names]. `summarize()` adds `stages` [[name, p50, p90, n]] and `tools` counts; Stats page shows both.
Dec 8: each day in `days` also has `ms` (avg answer) and `free` (no-model answers); the hub's `stats()` adds `prev` (requests, tokens, avg_ms, free_pct of the period before) for the Stats page's up/down arrows.
