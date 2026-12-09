---
type: code
area: hub
path: hub/helper_link.py
summary: "Main hub side of the second Nano: find, pair, hello every 30 s, use its brain and speech-to-text"
aliases: [helper_link.py]
tags: [code, hub, helper]
updated: 2026-12-09
---
# hub/helper_link.py

`Helper(path, log, get_keys, pc_up)` in [[hub-nano_hub]] (`Hub.helper`, thread `helper-nano`). Finds the helper by UDP broadcast on 47334 (every interface's `brd` + 255.255.255.255) or `HUB_HELPER`; pairs once with a random token (`~/.jarvis-hub/helper.json`); `/hello` every 30 s sends `SHARED_KEYS` (free brains + Telegram + Govee, never Claude) and gets health (llm, stt, temp, mem).

- `think(messages)`: used by `Hub._helper_think` when offline (instead of `OFFLINE`) or when every free brain failed.
- `stt(wav)`: `transcribe()` tries it after Groq Whisper, before the hub's own tiny.en.
- Fails = rested 60 s; stale after 90 s; no helper = old behaviour. `describe()` answers "is the helper on?" (`ASK`). `summary()` goes in Stats (`s["helper"]`).
Other side: [[hub-helper_node]]. Setup: `hub/HELPER.md`. Tests: `tests/test_hub_helper.py`.
