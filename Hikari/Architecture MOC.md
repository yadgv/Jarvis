---
type: moc
tags: [moc, architecture]
summary: "How the PC app, room hub and phone fit together"
updated: 2026-12-03
---
# Architecture MOC

```
iPhone ──Siri/web──▶ Room hub (Nano) ──LAN 47330/47331──▶ PC Hikari
   └──Telegram──────▶ PC (or hub when PC off)
```
- [[PC Hikari]]: main assistant on the Windows PC ([[Root files MOC]])
- [[Room hub]]: Jetson Nano, always on ([[Hub code MOC]])
- [[Phone app]]: Siri Shortcut + web app through the hub
- [[LLM routing]]: which brain answers ([[Brain MOC]])
- Hearing/speaking: [[Audio MOC]]
- [[CI and updates]]

## One turn on the PC
wake word ([[audio-wakeword]]) → record ([[audio-recorder]], [[audio-smart_turn]]) → STT ([[audio-stt]]) → fixed command? ([[brain-offline]]) → cache ([[brain-cache]]) → model ([[brain-llm]] via [[brain-providers]], tools from [[skills-registry]]) → TTS ([[audio-tts]]) → follow-up window ([[main]])
- [[Persona]]: one persona text for PC and hub (persona/)
