---
type: code
area: skills
path: skills/jobs.py
summary: "Standing jobs and watchers: 'every weekday at 8, tell me the weather and my first meeting', 'every Monday at 9, sum up my unread email', 'check every "
aliases: [jobs.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/jobs.py

Standing jobs and watchers: "every weekday at 8, tell me the weather and my first meeting", "every Monday at 9, sum up my unread email", "check every 15 minutes and tell me when Mom emails".

## Docstring (more)
Idea from GAIA's workflows (github.com/theexperiencecompany/gaia). Each job is
a prompt Hikari runs on a schedule in the background (no conversation history,
read-only tools only). A watcher only speaks up when the answer is new.
Saved in memory/jobs.json, so they survive a restart.

## Public names
- `next_run`
- `schedule_job`
- `describe`
- `list_jobs`
- `cancel_job`
- `run_one`
- `start`

## Uses
`brain`, `skills`

## Tests
`tests/test_jobs.py`

## Lines
240

Part of [[Skills]]
