---
type: code
area: audio
path: audio/stt.py
summary: "Speech-to-text: PC GPU first (English), then Groq whisper-large-v3, Cohere for Arabic, local faster-whisper fallback"
aliases: [stt.py]
tags: [code, audio]
updated: 2026-12-27
---
# audio/stt.py

Dec 27: English is read on the PC's GPU first ([[audio-gpu_stt]]), and so are name second opinions; everything below is the backup, and what hears Arabic.

Speech-to-text. `STT_ENGINE="cloud"` (default): Groq's free `whisper-large-v3` with the word hint (skipped while he speaks Arabic); other detected languages are re-read as the current one; Arabic is re-heard by Cohere's free Arabic model when `COHERE_API_KEY` is set. 429 = rest that service for retry-after, doubled on each 429 in a row (max 1 h), one log line with when it's back; the Arabic retry respects the rest too. Near-silent audio (`_quiet`, RMS < `QUIET_RMS`) skips the cloud: local VAD drops it free. Offline/quota/error or `STT_ENGINE="local"`: local faster-whisper as before. The "was that his name?" check is local, with Groq only as the tie-breaker (Dec 22).

## Public names
- `words`
- `hint`
- `transcribe`
- `name_second_opinion`

## Uses
`brain`

## Lines
254

Part of [[Audio MOC]]

Dec 22: `transcribe()` runs the result through [[mishears]] (repeated word hint cut out, misheard commands put right). `name_second_opinion(audio, lang)`: Groq `whisper-large-v3-turbo` with no hint for a short word that may be his name (max `NAME_CLOUD_HOUR` = 40 an hour); used by [[audio-wakeword]].
