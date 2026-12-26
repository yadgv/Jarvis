---
type: code
area: hub
path: hub/hub_claude.py
summary: "Claude on the hub while the PC is off: Claude Code in Docker (subscription) or the API, monthly cap"
aliases: [hub_claude.py]
tags: [code, hub]
updated: 2026-12-26
---
# hub/hub_claude.py

Claude for the hub when the PC is off ("think hard", "ask Claude", "use Claude"). Saying it by name is his yes for that one question; never used otherwise.

- **Way 1 (preferred):** Claude Code CLI on his subscription. JetPack 4 (Ubuntu 18.04, glibc 2.27, 2 GB) is below Claude Code's minimum (Ubuntu 20.04+), so `hub/install_claude_hub.sh` builds an Ubuntu 22.04 Docker image `hikari-claude` and writes `~/.jarvis-hub/claude` (wrapper, `--memory 900m`). Token from `claude setup-token` on the PC, kept in `~/.jarvis-hub/claude_token.env` (600). Edit/Bash/Write tools disabled.
- **Way 2:** Anthropic API with `ANTHROPIC_API_KEY` in `keys.env` (paid), model `HUB_CLAUDE_MODEL` (default claude-sonnet-5-6, $2/$10 per million tokens, low effort, 4,000 token limit because it always thinks before answering).
- **Caps:** `HUB_CLAUDE_MONTHLY_CALLS` (60) for both, `HUB_CLAUDE_MONTHLY_USD` (5) for the API; counts in `~/.jarvis-hub/claude_usage.json`.
- Any failure or cap: falls back to the free brain and says why.

Public: `ask(text, keys)` -> `(reply, None)` or `(None, why)`, `way`, `usage`, `over_cap`.

Tests: `tests/test_hub_claude.py`. Used by [[hub-nano_hub]] `_remote`.
