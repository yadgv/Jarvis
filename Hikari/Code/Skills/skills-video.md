---
type: code
area: skills
path: skills/video.py
summary: "Loop/pause/play/restart/skip/seek/speed the video he's watching (browser extension, VLC/Media Player keys)"
aliases: [video.py]
tags: [code, skills]
updated: 2026-12-16
---
# skills/video.py

"Loop the video", "put it on repeat", "skip 30 seconds", "go back 10", "jump to 2:15", "play it at 1.5x", "start it over".

Browser videos go through [[skills-browser_bridge]] `video()` (Hikari eyes extension 1.3: reload it once). Without the extension: VLC in front gets L (cycles loop), Media Player gets Ctrl+T; play/pause fall back to media keys; anything else says it can't (never claims it).

## Public names
- `video_control` (tool)

Tests: tests/test_pc_wave4.py.

Part of [[Skills]]
