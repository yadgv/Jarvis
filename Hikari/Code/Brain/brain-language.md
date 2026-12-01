---
type: code
area: brain
path: brain/language.py
summary: "Two languages, two names: Hikari speaks English, Nour speaks Arabic"
aliases: [language.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/language.py

Two languages, two names: Hikari speaks English, Nour speaks Arabic.

## Docstring (more)
He switches by itself to the language you speak (AUTO_LANGUAGE), or when you
say so ("speak Arabic", "تكلم إنجليزي"). The choice is saved in
memory/language.json so it survives a restart. The voice follows the text,
not the mode: Arabic words are read in Nour's voice, English in Hikari's, so a
translation like "Hello in Arabic is مرحبا" sounds right.

## Public names
- `current`
- `set_language`
- `normalize_code`
- `name`
- `detect`
- `is_arabic`
- `heard`
- `switch_request`
- `prompt_line`
- `split_runs`
- `voice_for`

## Uses
`brain`

## Tests
`tests/test_language.py`

## Lines
160

Part of [[Brain MOC]]
