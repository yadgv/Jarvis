---
type: code
area: hub
path: hub/helper_node.py
summary: "Runs on the second Nano: local brain (llama.cpp Docker), Whisper base.en, Telegram standby"
aliases: [helper_node.py]
tags: [code, hub, helper]
updated: 2026-12-09
---
# hub/helper_node.py

Service `jarvis-helper` on the second Nano (`hub/install_helper.sh`, `hub/jarvis-helper.service`; restarts daily and fast-forwards to the newest release). HTTP on 47335: `/pair` (first hub wins, `~/.jarvis-helper/token`), `/hello`, `/think`, `/stt` (token header `X-Hikari-Token`); UDP 47334 answers discovery.

- Brain: llama.cpp server in Docker (`hikari-llm`, `ghcr.io/ggml-org/llama.cpp:server`, CPU, 127.0.0.1:8080), default `ggml-org/gemma-3-1b-it-GGUF:Q4_K_M` (~5 tok/s on a Nano). Fixed short system prompt (cached); the time goes on the last user turn. Max 120 tokens.
- STT: faster-whisper `base.en` int8, one at a time.
- Standby: `hub_telegram.loop` runs when no hello for 180 s (main hub down); answers with [[hub-free_brains]] then the local model.
Hub side: [[hub-helper_link]].
