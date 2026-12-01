---
type: code
area: brain
path: brain/auto_memory.py
summary: "Remember things without being asked: after each conversation turn, a quick background call picks out lasting facts about him ('his sister is Mona', 'h"
aliases: [auto_memory.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/auto_memory.py

Remember things without being asked: after each conversation turn, a quick background call picks out lasting facts about him ("his sister is Mona", "he works Saturdays") and saves them to memory/facts.json.

## Docstring (more)
Adapted from OpenJarvis's memory/extractor.py (github.com/open-jarvis/OpenJarvis,
Apache License 2.0): same prompt idea, JSON-array answer, forgiving parser,
and it never raises. Turn off with AUTO_MEMORY = False in config.py.

## Public names
- `parse`
- `extract`
- `grounded`
- `worth_checking`
- `run_in_background`

## Uses
`brain`

## Tests
`tests/test_auto_memory.py`

## Lines
118

Part of [[Brain MOC]]
