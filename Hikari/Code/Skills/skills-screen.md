---
type: code
area: skills
path: skills/screen.py
summary: "Look at the screen: 'what's on my screen?', 'read me that error', 'which tab is open?'"
aliases: [screen.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/screen.py

Look at the screen: "what's on my screen?", "read me that error", "which tab is open?". Takes a screenshot of the main screen and asks a vision model about it (only when you ask; nothing is saved).

## Docstring (more)
Step 1 of screen control: looking only. Clicking and typing come later.
Needs Pillow (pip install pillow).

## Public names
- `capture`
- `create`
- `look_at_screen`
- `explain_screen`

## Uses
`brain`, `skills`

## Tests
`tests/test_screen.py`

## Lines
221

Part of [[Skills]]
