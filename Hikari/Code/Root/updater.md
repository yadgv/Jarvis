---
type: code
area: root
path: updater.py
summary: "Hikari keeps himself up to date from GitHub releases, and rolls back a bad one"
aliases: [updater.py]
tags: [code, root]
updated: 2026-12-22
---
# updater.py

Hikari keeps himself up to date from GitHub releases, and rolls back a bad one.

## Docstring (more)
Every merge to main that passes the tests becomes a release (a "v..." tag, see
.github/workflows/release.yml). When Hikari starts (the PC, gui.py / main.py)
or the room hub starts and every night at 3 (hub/nano_hub.py):

  1. git fetch, find the newest release tag on origin/main.
  2. If it's newer than what's here, fast-forward to it (your own edits are
     stashed and put back), re-install requirements.txt if it changed (PC only),
     and restart.
  3. If the new version then stops twice before it has run for a minute,
     go back to the previous version, skip that release, and say so.

Only on the main branch of a git checkout; HIKARI_NO_UPDATE=1 turns it off.
Your memory/, .env and settings are not in git, so updates never touch them.
Kept to Python 3.8 and the standard library: the Nano runs this too.

## Public names
- `log`
- `git`
- `load`
- `save`
- `latest_release`
- `update`
- `roll_back`
- `restart`
- `on_start`
- `pop_note`
- `update_now`
- `roll_back_now`

## Tests
`tests/test_updater.py`

## Lines
220

Part of [[PC Hikari]]
Dec 3: `latest_release(min_age=)` (newest release old enough, by version order), `backup(folder, tag)` before each update, `on_start(healthy_after=)` (hub uses 600 s).


## While running (Dec 10)
`start_watch()` (from [[main]]) checks every 30 min; `check_while_running()` takes a new release only when idle: no Hikari request and no key/mouse input for 10 min, and no background job running. Then it restarts and says "I've updated myself to ...". `brain/llm.py` sets `last_turn`.

Dec 21: `git stash` runs with `-c user.name=Hikari -c user.email=hikari@localhost` (the Nanos have no git identity; an edited copy never updated) and logs when it fails.

Dec 22: `restart()` marks every open file close-on-exec first (`_close_on_exec`). OpenCV's webcam stayed open across `execv`, so after each update the hub's own camera was "busy" until a USB reset.
