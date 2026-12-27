---
type: moc
tags: [moc, audio]
summary: "Hearing and speaking: wake word, recording, STT, TTS."
updated: 2026-12-27
---
# Audio MOC

Hearing and speaking: wake word, recording, STT, TTS.

- [[audio-ducking]]: Turns music down while Hikari listens and talks, then back up
- [[audio-recorder]]: Records from the mic until you stop talking
- [[audio-smart_turn]]: Smart Turn: has he finished talking, or is he just pausing to think?
- [[audio-gpu_stt]]: English heard on the PC's GPU first, for the hub too
- [[audio-stt]]: Speech-to-text: Groq large Whisper first, Cohere for Arabic, local Whisper fallback
- [[audio-tts]]: Text-to-speech
- [[audio-echo]]: what the PC just said, so the room hub ignores it
- [[audio-wake_reply]]: What Hikari says when you call him: 'Sir?', 'Yes, sir?'
- [[audio-wakeword]]: Listens for 'Hey Hikari' using openWakeWord (free, runs on the Pi), and for just 'Hikari' (WAKE_ON_NAME) with a two-step check: a short word said on i
- Dec 3: runtime mic check [[mic_health]] (dead = pure zeros, deaf = woken turns that hear nothing).

- [[mishears]]: misheard commands put right, PC + hub (Dec 22)
