---
type: code
area: skills
path: skills/self_suggest.py
summary: "Weekly ideas for upgrading himself (free models only), saved to [[Suggestions]] and top 3 sent to his phone"
aliases: [self_suggest.py]
tags: [code, skills]
updated: 2026-12-08
---
# skills/self_suggest.py

Weekly ideas for upgrading himself. Sunday 8 PM (`SELF_SUGGEST_DAY/HOUR`, or the next start if missed) he reads his last week of requests ([[stats_log]]), open [[Known issues]] and new voice-assistant repos on GitHub, and asks a free model (`llm.complete(free_only=True)`, never Claude) for up to `SELF_SUGGEST_MAX` ideas. Ideas matching a skill in [[Skills]], a [[Decisions log]] row or an earlier suggestion are skipped.

Rows go in [[Suggestions]] (`Hikari/00 Inbox/Suggestions.md`) with status new/yes/no/built. The top 3 go to Telegram; replying "yes 2" / "no 2" sets the status (handled in [[telegram_bot]] before the brain). Run once by hand: `python -m skills.self_suggest`.

## Public names
- `run`, `due`, `start`
- `read_rows`, `write_rows`, `set_status`, `handle_reply`
- `github_ideas`, `usage`, `known_skills`, `decisions`, `open_issues`, `is_duplicate`

## Uses
`brain.llm`, `stats_log`, `telegram_bot`, `memory/self_suggest.json`

## Tests
`tests/test_self_suggest.py`

Part of [[Skills]]
Dec 8: freeze lifted, `SELF_SUGGEST_FIXES_ONLY`/`FIXES_PROMPT` removed; features again. Old: Dec 3 (C5): `SELF_SUGGEST_FIXES_ONLY` (default on, feature freeze): `FIXES_PROMPT` asks only for fixes from open issues and his week, skips the GitHub repo search, and the phone message says "Fixes I could make this week".
