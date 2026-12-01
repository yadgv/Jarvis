---
type: issue
tags: [issue]
summary: "Open problems as of Dec 1 2026; update when fixed"
updated: 2026-12-01
---
# Known issues

- [ ] PC ↔ hub pairing discovery fails ("not paired yet"). Workaround: copy PC `.env` to Nano `~/.jarvis-hub/keys.env`. [[room_hub]], [[hub-nano_hub]]
- [ ] Govee H6004 doesn't answer LAN scan; needs `GOVEE_API_KEY` (cloud). [[Govee bulb]]
- [ ] Nano Bluetooth hci0 up but can't scan. [[Jetson Nano]]
- [ ] Screen tasks need Claude, so they stall until ziad approves the paid call (seen in log Dec 1). [[skills-computer]], [[brain-paid]]
- [ ] Dec 1: hub stopped answering; ziad suspects Fish Audio (credits/key). Hub now falls back to espeak and backs off 30 min on 401/402/403; waiting on the hub log to confirm. [[hub-nano_hub]]
- [ ] Phone app step 2 (web app) not built. [[Phone app]]

- [ ] OneDrive Documents refuses Python writes on ziad's PC (Errno 2); 3D parts fall back to `~/Jarvis 3D`. Likely Windows Controlled Folder Access: allow python.exe there to keep them in Documents. [[skills-cad]]

Daily log review runs at 9 PM in its own thread.
