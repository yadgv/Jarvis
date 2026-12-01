---
type: code
area: root
path: try_voices.py
summary: "Hear the offline voices (used when there's no internet) and pick one"
aliases: [try_voices.py]
tags: [code, root]
updated: 2026-12-01
---
# try_voices.py

Hear the offline voices (used when there's no internet) and pick one.

## Docstring (more)
python try_voices.py            every voice in OFFLINE_VOICES, one after another
    python try_voices.py fable      just one
    python try_voices.py fable george "Your custom line, sir."

Then set OFFLINE_VOICE in config.py to the one you like (or tell Hikari
"use the fable voice offline"). The first run downloads each voice into voices/.

## Public names
- `main`

## Uses
`audio`

## Lines
26

Part of [[PC Hikari]]
