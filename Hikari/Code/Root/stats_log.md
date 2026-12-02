---
type: code
area: root
path: stats_log.py
summary: "One line per request (device, model, tokens, time) for the Stats page; shared by PC and hub"
aliases: [stats_log.py]
tags: [code, root]
updated: 2026-12-02
---
# stats_log.py

One JSON line per answered request: `t`, `dev` (pc/hub/telegram), `q`, `models` {name: [in, out]}, `ms`, `nomodel`. Keeps the newest 3000. `summarize()` gives totals, tokens per day (Claude separate), model mix, devices, hour of day, FAQ (repeats by key words), slowest. Python 3.8, stdlib (runs on the Nano).
PC writes `memory/requests.jsonl` via [[brain-usage]] (`begin`/`end` around `llm.think_stream`); hub writes `~/.jarvis-hub/requests.jsonl` for what it answered itself. Shown at `/stats.html` in the phone web app ([[hub-phone_api]]).
Dec 2 (more stats): `summarize(now=)` also gives `today`, `free_pct`, `claude_requests`, `avg_ms`/`median_ms`, `tokens_per_request`, `streak`, `active_days`, `busiest_day`, `model_tokens`, `model_speed`, `weekdays`.
