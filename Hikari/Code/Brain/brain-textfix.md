---
type: code
area: brain
path: brain/textfix.py
summary: "Clean up text before it's drawn or spoken"
aliases: [textfix.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/textfix.py

Clean up text before it's drawn or spoken.

## Docstring (more)
Models write curly quotes, odd spaces (5 V with a thin space), Ω and °, and
markdown. Worse, a reply read with the wrong encoding turns "servo's" into
"servoâs" and "220Ω" into "220Î©", which the whiteboard draws as junk and
the voice reads out letter by letter. fix() repairs and normalizes;
for_speech() also turns symbols into words.

## Public names
- `fix`
- `for_speech`

## Tests
`tests/test_textfix.py`

## Lines
66

Part of [[Brain MOC]]
