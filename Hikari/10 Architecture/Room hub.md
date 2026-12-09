---
type: note
tags: [architecture, hub]
summary: "Jetson Nano room speaker: what it does, install, logs"
updated: 2026-12-09
---
# Room hub

Code: [[Hub code MOC]] ([[hub-nano_hub]], [[hub-room_music]], [[hub-hub_telegram]], [[hub-hub_tasks]], [[hub-autonomy]], [[hub-oled]], [[hub-presence]]). PC side: [[room_hub]].

Runs `hub/nano_hub.py` on the [[Jetson Nano]] (Python 3.8, venv `~/.jarvis-hub/venv`, service `jarvis-hub`).
Optional second Nano = helper (local brain offline, Whisper base.en, Telegram standby): [[hub-helper_link]], `hub/HELPER.md`.
- Wake word, STT, local TTS; hands requests to [[PC Hikari]] when the PC is on, else lite mode on free cloud APIs; offline = fixed commands
- Music: `hub/room_music.py` (yt-dlp + mpv)
- Routines: good morning, set the mood, good night, focus, party, movie, leaving, home
- Telegram while PC is off: `hub/hub_telegram.py`
- On its own: activity log, "update me" / "I'm home" report, 15-min email watcher with Telegram pings, nightly calendar organizer (suggests, adds only after a yes): `hub/hub_tasks.py`. The hub pulls the PC's free keys at first contact after every start/update ("update yourself", nightly, install_nano.sh), then every 6 h; PC off = keeps its saved keys
- OLED screen: `hub/oled.py`
- Home/away from his iPhone: `hub/phone_presence.py`, see [[hub-phone_presence]] (setup: `hub/PHONE.md` step 5)
- Desk presence sensor (LD2410C on UART pins 8/10): `hub/presence.py`, see [[hub-presence]]
- Phone API + web app: see [[Phone app]], [[hub-phone_api]]
- Install/update: `wget -qO- https://raw.githubusercontent.com/yadgv/Jarvis/main/hub/install_nano.sh | bash`
- Logs: `journalctl -u jarvis-hub -n 30 --no-pager`
