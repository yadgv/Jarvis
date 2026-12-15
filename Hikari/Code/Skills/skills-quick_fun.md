---
type: code
area: skills
path: skills/quick_fun.py
summary: "Coin, dice, random number, 'pick X or Y', days until a date/holiday: instant, offline"
aliases: [quick_fun.py]
tags: [code, skills]
updated: 2026-12-15
---
# skills/quick_fun.py

Little everyday answers with no model and no internet.

## Docstring (more)
"Flip a coin"                    "Roll a dice" / "roll two dice" / "roll a d20"
    "Pick a number from 1 to 50"     "Pick pizza or burgers" / "choose between X, Y or Z"
    "How many days until Christmas?" "How long until March 3rd?" / "days till new year"

brain/offline.py calls parse() before any model, so these are instant and free.

## Public names
- `parse`
- `coin`
- `dice`
- `pick`
- `days_until`

Called from [[brain-offline]] `_command`. Tests: tests/test_pc_wave2.py.

## Lines
127

Part of [[Skills]]
