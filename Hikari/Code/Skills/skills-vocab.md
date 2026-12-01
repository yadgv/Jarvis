---
type: code
area: skills
path: skills/vocab.py
summary: "Teach Hikari's hearing a word: 'Hikari, learn the word breadboard'"
aliases: [vocab.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/vocab.py

Teach Hikari's hearing a word: "Hikari, learn the word breadboard".

## Docstring (more)
Speech recognition (Whisper) guesses from sound, so a word it doesn't expect
comes out as a sound-alike ("bare book" for breadboard). Words saved here are
given to it as a hint every time it listens (see audio/stt.py).

## Public names
- `learn_word`
- `forget_word`

## Uses
`brain`

## Lines
52

Part of [[Skills]]
