---
type: code
area: skills
path: skills/macros.py
summary: "Voice macros: 'when I say 'study time', open Canvas, Apple Music and Notes'"
aliases: [macros.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/macros.py

Voice macros: "when I say 'study time', open Canvas, Apple Music and Notes".

## Docstring (more)
Hikari saves the steps in memory/macros.json and, when he hears the phrase
again, runs each step through the simple-command parser in brain/offline.py,
so no model (and no internet) is needed to save or run one.

## Public names
- `split_steps`
- `save_macro`
- `delete_macro`
- `list_macros`
- `find`
- `run_macro`
- `parse`

## Uses
`brain`, `skills`

## Tests
`tests/test_macros.py`

## Lines
221

Part of [[Skills]]
