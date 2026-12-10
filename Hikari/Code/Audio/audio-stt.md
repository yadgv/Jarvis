---
type: code
area: audio
path: audio/stt.py
summary: "Speech-to-text: Groq whisper-large-v3 first, Cohere for Arabic, local faster-whisper fallback"
aliases: [stt.py]
tags: [code, audio]
updated: 2026-12-10
---
# audio/stt.py

Speech-to-text. `STT_ENGINE="cloud"` (default): Groq's free `whisper-large-v3` with the word hint (skipped while he speaks Arabic); other detected languages are re-read as the current one; Arabic is re-heard by Cohere's free Arabic model when `COHERE_API_KEY` is set. 429 = rest that service for retry-after, doubled on each 429 in a row (max 1 h), one log line with when it's back; the Arabic retry respects the rest too. Near-silent audio (`_quiet`, RMS < `QUIET_RMS`) skips the cloud: local VAD drops it free. Offline/quota/error or `STT_ENGINE="local"`: local faster-whisper as before. The "was that his name?" check stays local.

## Public names
- `words`
- `hint`
- `transcribe`

## Uses
`brain`

## Lines
254

Part of [[Audio MOC]]
