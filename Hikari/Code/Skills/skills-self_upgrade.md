---
type: code
area: skills
path: skills/self_upgrade.py
summary: "'Upgrade yourself' / doing badly: the council picks upgrades, Claude Code makes them as gated PRs; undo"
aliases: [self_upgrade.py]
tags: [code, skills]
updated: 2026-12-10
---
# skills/self_upgrade.py

PC side of self-upgrade (Dec 8, ziad). Shared logic in [[upgrade_core]]; hub side [[hub-hub_upgrade]].

1. **Candidates** (no model): `upgrade_core.signals` on `memory/requests.jsonl` + `jarvis.log` (slow reply p50 > 4 s, same ask again < 3 min, "that's not what I asked", errors repeated 3+, misheard wakes 5+, offline fallbacks 3+), plus 3 open [[Known issues]] and `yes` rows of [[Suggestions]]. "upgrade yourself to <x>" = just <x>, no council.
2. **Council** ([[council]], free) picks up to `SELF_UPGRADE_MAX` (2) by number.
3. **Claude Code** (`claude -p`, his plan, API key stripped) per pick in its own `git worktree` (`memory/upgrades/`) on `hikari/upgrade-<date>-<slug>` from origin/main. Allowed: Read/Edit/Write/Glob/Grep, python/pytest, git diff/status/log. Denied: web, push, commit, checkout/reset, gh, curl, rm, Edit of protected files.
4. **Gates** (outside what it can edit): `upgrade_core.guard` (protected files, secrets, removed/skipped tests, 800-line cap), then the whole suite: no new failures vs main (baseline run once per run).
5. **PR**: commit, push, `gh pr create`, `gh pr merge --auto --squash` (else one background `gh pr checks --watch` then merge).

Triggers: `skills.route` runs `upgrade_yourself` / `undo_last_upgrade` / `upgrade_status` directly (never `update_hikari`); results spoken as is (`DONE` prefix, [[brain-llm]]). Auto: hourly `check()` (main.py `start()`), score >= `SELF_UPGRADE_AUTO_SCORE` (3), at most every `SELF_UPGRADE_AUTO_HOURS` (24): **runs silently, then tells him** (ziad). `SELF_UPGRADE_DAILY_RUNS` (3) caps all runs.
Undo: newest `hikari/upgrade-*` PR on GitHub (hub's too) not yet undone: open = closed; merged = `git revert` PR `hikari/undo-upgrade-N`, auto-merge.
Reports: `tell()` = voice + Telegram + `room_hub.push_news` (hub activity log, "update me").
Logs: `memory/upgrades.jsonl` (proposal with council verdict/votes, result, undo), `memory/self_upgrade.json`, council debate in `memory/council.jsonl`.
Tests: `tests/test_self_upgrade.py`.
Part of [[Skills]]
Dec 9: these asks are `hard` in [[brain-llm]] (skip local model, quick commands and the answer cache), or the local model answered them itself.
Dec 10: real cancel. "stop/cancel the upgrade", or a bare "no"/"stop"/"never mind" within 10 min of a running start (`cancel_wanted`, also `hard` in [[brain-llm]]) -> `cancel_upgrade`: sets `_cancel`; `_sh` kills the running command tree (Claude Code, tests; taskkill /T on Windows); checkpoints drop the branch before push; a PR opened at that moment is closed; remaining picks skipped; "Nothing was pushed." Just finished (< 30 min) = undo. Hub-run upgrades have no cancel yet.
