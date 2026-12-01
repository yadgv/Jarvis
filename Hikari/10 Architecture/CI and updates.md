---
type: note
tags: [architecture, ci]
summary: "`tests.yml`: ruff, pytest (Ubuntu + Windows), `run_tests.py --offline`, hub py3.8 compile + shellcheck"
updated: 2026-12-01
---
# CI and updates

- `tests.yml`: ruff, pytest (Ubuntu + Windows), `run_tests.py --offline`, hub py3.8 compile + shellcheck
- `release.yml`: every green merge to main → tag + GitHub Release
- `updater.py`: PC updates on start; Nano nightly 3 AM + "update yourself"; rolls back after 2 quick crashes. `HIKARI_NO_UPDATE=1` disables.
- PRs auto-merge once checks pass.
