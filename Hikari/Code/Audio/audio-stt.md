---
type: code
area: audio
path: audio/stt.py
summary: "Speech-to-text: Groq whisper-large-v3 first, Cohere for Arabic, local faster-whisper fallback"
aliases: [stt.py]
tags: [code, audio]
updated: 2026-12-07
---
# audio/stt.py

Speech-to-text. `STT_ENGINE="cloud"` (default): Groq's free `whisper-large-v3` with the word hint (skipped while he speaks Arabic); other detected languages are re-read as the current one; Arabic is re-heard by Cohere's free Arabic model when `COHERE_API_KEY` is set. 429 = rest that service until retry-after. Offline/quota/error or `STT_ENGINE="local"`: local faster-whisper as before. The "was that his name?" check stays local.

## Public names
- `words`
- `hint`
- `transcribe`

## Uses
`brain`

## Lines
254

Part of [[Audio MOC]]
