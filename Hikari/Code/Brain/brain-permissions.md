---
type: code
area: brain
path: brain/permissions.py
summary: "Permission tiers: safe / ask first (CONFIRM + his yes next turn) / never (keys, config, safety, Hikari's own folder)"
aliases: [permissions.py]
tags: [code, brain, safety]
updated: 2026-12-10
---
# brain/permissions.py

Permission tiers for every tool, checked in `skills.run()` before the tool runs.

- **safe**: runs at once.
- **ask**: a skill adds `"ask": fn(args) -> question or ""`. First call is held and returns `CONFIRM: ...`; it only runs when called again with the same args + `confirmed=true`, in a later turn, within 10 min, and his message that turn sounds like a yes (`sounds_like_yes`, English + Arabic). So the model, a scheduled job or text in an email can't approve it. Newest question per tool wins; `cancel=true` drops it. A held tool stays in `pick_tools` so his "yes" reaches it.
- **never**: path-like args naming `.env`, keys.env, config.py, safety.py, permissions.py, .git/.ssh/.aws, private keys, browser login stores, or any absolute path inside Hikari's own folder (it sits in Downloads, which files.py may use). `files.allowed()` also refuses these. Free-text tools (web_search, claude_code, council...) are exempt from the path rule.
- `memory/permissions.json` `{"always_allow": [tool names]}` turns the question off for tools he trusts; edited by hand only (not by voice), never lifts "never".

## Public names
- `gate`, `protected`, `never`, `sounds_like_yes`, `pending_names`, `add_confirm_param`, `summary`

## Tests
`tests/test_more_control.py`

Part of [[Brain MOC]]
- Dec 10 log: if he said yes to the held question and the model calls the tool again without confirmed=true, it runs. Before, the re-ask reset the question to this turn and the confirmed call right after was refused, so "Yes" to "shut down the PC?" did nothing.
