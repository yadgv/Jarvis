---
type: code
area: audio
path: audio/tts.py
summary: "Text-to-speech"
aliases: [tts.py]
tags: [code, audio]
updated: 2026-12-03
---
# audio/tts.py

Text-to-speech. Order: Fish Audio voice (online) -> Piper 'Alan' (local) -> pyttsx3 (system voice). If Fish Audio fails (no internet, bad key, out of credits) it drops to the next one. `synthesize()` records each line in [[audio-echo]] so the room hub ignores it.

## Docstring (more)
Fish Audio is streamed: synthesize() starts downloading straight away in the
background, and play() starts the speakers on the first few hundred
milliseconds of audio instead of waiting for the whole sentence.

## Public names
- `offline_voice`
- `voice_names`
- `preview`
- `preview_online`
- `speak_system`
- `StreamClip` (class)
- `MultiClip` (class)
- `synthesize`
- `stop`
- `level`
- `play`
- `speak`

## Uses
`brain`

## Tests
`tests/test_tts_stream.py`

## Lines
547

Part of [[Audio MOC]]
