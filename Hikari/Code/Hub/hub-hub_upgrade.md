---
type: code
area: hub
path: hub/hub_upgrade.py
summary: "'Upgrade yourself' at the hub: to the PC, queued while it's off, done on the hub after 3 h"
aliases: [hub_upgrade.py]
tags: [code, hub]
updated: 2026-12-08
---
# hub/hub_upgrade.py
`HubUpgrader` ([[hub-nano_hub]] `self.upgrader`, `answer()` in `_answer` before UPDATE_ASK, `loop()` every 5 min).
- PC on: forwards to PC ([[skills-self_upgrade]]). PC off: `~/.jarvis-hub/upgrade_queue.json`; handed to the PC when it reports in; if still off after `HUB_UPGRADE_WAIT_H` (3) h, does it here (ziad).
- On the hub: candidates from `~/.jarvis-hub/requests.jsonl` + `journalctl -u jarvis-hub` + Known issues; council picks 2; Claude Code via `~/.jarvis-hub/claude-work <dir>` (Docker, only the worktree mounted, runs as ziad); [[upgrade_core]] `guard`; push with `HUB_GITHUB_TOKEN` through an askpass script (never argv); PR via REST; `merge_when_green` polls check-runs and squash-merges. Each job counts toward [[hub-hub_claude]]'s monthly cap. No local test run (Nano can't); GitHub CI is the test gate.
- Undo with the PC off (and a token): closes the open PR or opens a revert PR.
- PC news: [[room_hub]] heartbeat carries `news` (PC self-upgrade results) -> `PC.heard_from(news=)` -> activity log.
Needs ziad: re-run `hub/install_claude_hub.sh` (adds python3 + `claude-work`), `HUB_GITHUB_TOKEN` in PC `.env` (paired over).
Tests: `tests/test_self_upgrade.py`.
