---
type: code
area: root
path: mishears.py
summary: "Commands Whisper gets wrong, put right (Walmart -> wall mode); shared by PC and hub"
aliases: [mishears.py]
tags: [code, root, audio]
updated: 2026-12-27
---
# mishears.py

`fix(text)`: when the whole sentence (his name and "please"/"sir" aside) is a known mishearing, returns the command he said: wall/desk/game/focus mode, lights off, projector on/off. Anything longer is left alone. Add new ones to `_COMMANDS`, with a case in `tests/test_hearing_dec22.py`.
`strip_hint(text, name, vocab)`: cuts out the word hint when Whisper repeats it.

Used by [[audio-stt]] and [[hub-nano_hub]]. Python 3.8, stdlib.

Part of [[Audio MOC]]

Dec 27: "World mode" -> wall mode (heard from a British test voice).
