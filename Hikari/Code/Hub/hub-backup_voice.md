---
type: code
tags: [code, hub]
summary: "Natural offline voice (Piper en_GB alan via sherpa-onnx) for when Fish Audio is down"
updated: 2026-12-21
path: hub/backup_voice.py
area: hub
aliases: [backup_voice.py]
---
# hub-backup_voice

`hub/backup_voice.py`: `pcm(text)` used by `Voice._local` / `reply` in [[hub-nano_hub]] before espeak-ng. The Piper binary needs glibc 2.29 (JetPack 4 has 2.27), so it never ran on either Nano; `sherpa-onnx==1.13.8` runs the same voice (2.x lost the espeak frontend, don't upgrade). Measured on B: load 5.6 s once, 0.6 s for 1.4 s of speech, 3 s for 7.3 s, ~200 MB RAM once used.

`install()` runs in a thread at every hub start: pip package + voice archive (hash checked) into `~/.jarvis-hub/voice`. Arabic still falls back to espeak-ng.

Test: tests/test_backup_voice.py.
