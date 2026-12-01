---
type: code
area: brain
path: brain/offline.py
summary: "The basics with no internet"
aliases: [offline.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/offline.py

The basics with no internet.

## Docstring (more)
1. Simple commands are understood right here, with no model at all: the time
   and date, timers, alarms, reminders, volume, play/pause/next, opening apps
   and locking the PC.
2. Anything else goes to the local Ollama model (config.LOCAL_MODEL, or
   OFFLINE_MODEL), with only the tools that work offline.
3. If there's no local model either, Hikari says briefly that it needs the
   internet.

Speech-to-text (faster-whisper), the wake word (openWakeWord) and the backup
voice (Kokoro/Piper) already run on the PC, so the whole loop works offline.

## Public names
- `quick`
- `needs_internet`
- `model_name`
- `target`
- `exclude`
- `system_prompt`
- `model_ready`
- `model_failed`

## Uses
`brain`, `skills`

## Tests
`tests/test_offline.py`

## Lines
303

Part of [[Brain MOC]]
