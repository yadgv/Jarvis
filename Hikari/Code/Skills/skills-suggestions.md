---
type: code
area: skills
path: skills/suggestions.py
summary: "Approve-later queue: background jobs can suggest an action, and it waits for his yes"
aliases: [suggestions.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/suggestions.py

Approve-later queue: background jobs can suggest an action, and it waits for his yes. E.g. a watch on his inbox notices "Mom asked if Sunday works" and suggests "reply to Mom that Sunday works"; Hikari mentions it, and nothing happens until he says yes in a later conversation turn.

## Docstring (more)
Idea from OpenJarvis's proactive tools (github.com/open-jarvis/OpenJarvis,
tools/proactive_tools.py, Apache-2.0), where agents queue actions for approval.
Jobs only get read-only tools, so this is the one way they can lead to an
action. An approved suggestion becomes an ordinary request: the normal tools
do it, with their own read-back steps (email still reads the draft back first).
Saved in memory/suggestions.json; suggestions expire after a day.

## Public names
- `pending`
- `suggest_action`
- `list_suggestions`
- `approve_suggestion`
- `dismiss_suggestion`
- `prompt_lines`

## Uses
`brain`

## Tests
`tests/test_suggestions.py`

## Lines
152

Part of [[Skills]]
