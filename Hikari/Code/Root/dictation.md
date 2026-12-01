---
type: code
area: root
path: dictation.py
summary: "Hold-a-key dictation: hold DICTATION_KEY, talk, let go, and your words are typed into whatever app you're in"
aliases: [dictation.py]
tags: [code, root]
updated: 2026-12-01
---
# dictation.py

Hold-a-key dictation: hold DICTATION_KEY, talk, let go, and your words are typed into whatever app you're in. Speech is turned into text on this PC (faster-whisper, the same as for "Hey Hikari"); nothing is sent anywhere.

## Docstring (more)
Idea from isair/jarvis and OpenLive's "Dictate" mode.
Needs: pip install pynput pyperclip pyautogui. Set DICTATION_KEY = None to turn off.

## Public names
- `start`

## Uses
`audio.stt`, `skills.text_tools`

## Tests
`tests/test_dictation_edit.py`

## Lines
90

Part of [[PC Hikari]]
