---
type: code
area: root
path: upgrade_core.py
summary: "Self-upgrade pieces shared by PC and hub: signals, council pick, Claude Code task text, diff gate"
aliases: [upgrade_core.py]
tags: [code, root]
updated: 2026-12-08
---
# upgrade_core.py
Python 3.8, stdlib. Used by [[skills-self_upgrade]] and [[hub-hub_upgrade]].
- `signals(entries, lines, days)` -> candidates `{kind, title, evidence, weight}`; `score()` sums real signals.
- `decide(cands, n, members)` -> council picks by number (verdict, then votes, then weight).
- `task(c, test_hint)` = `TASK` for Claude Code (vault first, smallest change, no keys, add a test, don't commit).
- `guard(names, patch)`: `PROTECTED` (config.py, brain/safety.py, updater.py, council.py, room_hub.py, self-upgrade files + tests, install_claude_hub.sh, .github/, .env, keys.env), `SECRET` patterns, removed `def test_`, skip/xfail, `MAX_LINES` 800.
- `UPGRADE`, `UNDO`, `STATUS` patterns; `details()`; `spoken(results)`.
Why the gate lives outside the agent: Darwin Gödel Machine (2025) saw a self-modifying agent fake its own test/detection results.
Tests: `tests/test_self_upgrade.py`.
