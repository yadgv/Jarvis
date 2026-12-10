---
type: code
area: root
path: mic_health.py
summary: "Runtime dead/deaf mic check shared by PC and hub: unmute/switch mic and say so once an hour"
aliases: [mic_health.py]
tags: [code, root, audio]
updated: 2026-12-10
---
# mic_health.py

Dec 3 (A1/A2 in [[Issues and fix plan]]). `MicHealth`: `chunk(peak, seconds)` → "dead" after 60 s of pure digital zeros (device/driver gone, mute, privacy block); `turn(text)` → "deaf" after 4 woken turns in a row whose STT was empty or Whisper silence junk ("you", "."). Quiet rooms don't trigger it: only woken turns count. `should_say(kind)` = once an hour. `shared` = one per process. Python 3.8, stdlib.
- PC: [[audio-wakeword]] returns `("mic_dead", None)`; [[main]] `mic_problem()` runs `recorder.check_mic()` (switches mic, reopens stream) and speaks `SAY[kind]` plus a Windows privacy tip if no mic hears.
- Hub: [[hub-nano_hub]] `Hub.mic_problem()` re-runs the PulseAudio unmute + 100%, restarts arecord, and speaks once an hour.

Dec 10: near-silence (loudest sample <= `mic_health.NEAR_SILENT`, 8) counts as a silent/dead mic, not only pure zeros.
