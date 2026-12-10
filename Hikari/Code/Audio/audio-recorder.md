---
type: code
area: audio
path: audio/recorder.py
summary: "Records from the mic until you stop talking"
aliases: [recorder.py]
tags: [code, audio]
updated: 2026-12-10
---
# audio/recorder.py

Records from the mic until you stop talking.

## Public names
- `open_stream`
- `calibrate`
- `is_speech`
- `record_until_silence`
- `chime`

## Uses
`audio`

## Tests
`tests/test_recorder.py`

## Lines
171

Part of [[Audio MOC]]

`check_mic()` runs before the stream opens: if the chosen mic sends only zeros (muted, Windows privacy block, default input switched), it tries the other input devices and uses the first that hears anything; if none can, Hikari says so and he can still type (Dec 2).

Dec 10: near-silence (loudest sample <= `mic_health.NEAR_SILENT`, 8) counts as a silent/dead mic, not only pure zeros.
