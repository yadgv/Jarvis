---
type: note
tags: [architecture, ci]
summary: "`tests.yml`: ruff, pytest (Ubuntu + Windows), `run_tests.py --offline`, hub py3.8 compile + shellcheck"
updated: 2026-12-03
---
# CI and updates

- `tests.yml`: ruff, pytest (Ubuntu + Windows), `run_tests.py --offline`, hub py3.8 compile + shellcheck
- `release.yml`: every green merge to main → tag + GitHub Release
- `updater.py`: PC updates on start; Nano nightly 3 AM + "update yourself"; rolls back after 2 quick crashes. `HIKARI_NO_UPDATE=1` disables.
- PRs auto-merge once checks pass.
- Dec 3 (C1): hub's 3 AM update only takes a release ≥24 h old (`SOAK`; the PC tries it first); "update yourself" still takes the newest. Hub rolls back a release that restarts 3× within 10 min (crash, or a hang the systemd watchdog kills: `WatchdogSec=300`, pinged from `Mic.read`). Tegra hardware watchdog (`RuntimeWatchdogSec=30`) reboots a frozen Nano. Before each update, small files of memory/ (PC) or ~/.jarvis-hub (hub) are zipped to `backups/pre-update-<tag>.zip` (newest 3). Never `apt upgrade` the Nano; install uses `apt-get install --no-upgrade`. Service/watchdog changes need `install_nano.sh` re-run once.
