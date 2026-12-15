---
type: log
tags: [handoff, ai]
summary: "Current task baton between Claude and Gemini; read first, update when you stop"
updated: 2026-12-15
---
# Handoff

Overwrite this when you stop working. Keep it short.

- **Agent:** Claude
- **Task:** Dec 15 hub wave: [[hub-power_guard]] (weak supply/heat -> eco/cool instead of brownout), Groq hearing budget in [[hub-hub_stt]] (spots to helper first, off Groq past 50%), [[hub-offline_math]], 4 GB swap in install_nano.sh, fewer permission asks ([[skills-windows_control]], email_action). **Next:** ziad re-runs install_nano.sh (swap); check `power guard:` and `groq_stt_today` on the Stats page.
- **Task:** Dec 15 log check: fake "Shutting down now"/"pausing the video now" claims caught ([[brain-llm]] _CLAIM), "Pc off" routes to pc_power, Fish reset retry ([[audio-tts]]), self-suggest prompt capped. **Next:** PC log stopped Dec 14 22:50 UTC and has no `[hub health]` lines yet; read them after PC + hub update, then fix hub hearing.
- **Task:** Dec 15: phone app upgrade ([[Phone app]]): hold-to-talk removed, Actions sheet (approve/deny/undo, [[hub-agency]]), settings, quick buttons, offline shell; camera page photo / what's this (free vision [[hub-hub_vision]]) / full screen / break nudge / Recent. **Next:** ziad: update the hub, re-add nothing (same URL); open the app, gear = settings, check-mark = actions.
- **Task:** Dec 14: hub deaf + current drain check. No SSH (see [[Known issues]]). Shipped [[hub-health]] self-check via the PC heartbeat. **Next:** after the hub's 3 AM update, read `[hub health]` in jarvis.log / `memory/hub_health.json`, then fix the hearing/power cause.
- **Task:** Dec 11: hub random mutes + better hearing when Groq rests ([[hub-mute]], [[hub-hub_stt]]). Button needs a held press and turns itself off if the wire floats; `mute: on (why)` log lines. Hearing: Groq → Cloudflare → helper → Gemini → local base.en.
- **Next (mute/hearing):** ziad: update the hub and re-run install_nano.sh (downloads base.en). If it still mutes: `journalctl -u jarvis-hub | grep 'mute:'`.
- **Task:** Dec 11: webcam (C510), all 6 ideas: [[camera]] core, [[skills-camera]] (PC), hub glue in [[hub-nano_hub]] (desk presence w/o sensor, wave, room watch photos, 'what's this?', /camera/snap). Tests: tests/test_camera.py.
- **Next (camera):** ziad: `python3.13 -m pip install "opencv-python-headless<5"` on the PC (or re-run install_nano.sh on the hub, HUB_CAMERA=0 in keys.env); plug in; try "what's this?", "read this label", "check my homework", "turn on room watch", "turn on hand control" then hold an open hand up 1.5 s, "camera off". See it: "show me the camera" (Telegram) or hub phone page > camera > preview on. Re-run install_nano.sh once (webcam USB rule). Tune hand/person thresholds ([[Known issues]]). GPU vision: re-run install_nano.sh (builds jetson-inference once, 45-90 min); check `journalctl -u hikari-vision -n 20` and the camera page (Recognition / GPU ms / RAM).
- **Task:** Dec 10: cat picture fix (see [[Known issues]]). PC was behind (#277); now idle auto-update, direct picture route, spoken failure reasons. ziad: restart Hikari once to pick it up.
- **Task:** Dec 10: Muse parity (ziad: "implement everything Meta's Muse can do"). Built: deep research + shopping research ([[skills-research]]), price watch ([[skills-shopping]]), pictures from a sentence ([[skills-images]]), Telegram photos via free vision, goals with check-ins ([[skills-goals]]), free-time finder ([[skills-calendar_events]]), email Hikari a job ([[hub-email_tasks]]). Skipped: buying/payments, phone calls to businesses, video avatar, glasses, cloud VM.
- **Next (Muse):** ziad: pull on PC + hub; try "research the best budget 3D printer under $300", "watch this price, tell me under $200", "make me a picture of...", a flyer photo on Telegram + "add this to my calendar", "my goal is...", "when am I free Thursday?", and an email to himself with subject "Hikari: ...". Optional: CLOUDFLARE_API_TOKEN/ACCOUNT_ID in .env for better pictures.
- **Task:** Dec 10: Groq Whisper free limit made the hub deaf (said "mic may be muted"). Now: longer rests on repeated 429s, spots skip Groq while limited (6/min, 60/h), hub says the real reason + back-at time once per 30 min ([[hub-nano_hub]], [[audio-stt]]).
- **Dec 10 PC:** real cause on the PC was the mic (dither-only after the driver crash), not Groq; near-silent mics now switch/warn.
- **Dec 10 presence:** stuck "out" fixed (Wi-Fi stay / wake with phone on Wi-Fi). PC was still on a62e160 (no updates pulled) at 03:05.
- **Next (hearing):** ziad: update the hub. Real fallback needs the helper Nano or `pip install faster-whisper` on the hub. Check `journalctl -u jarvis-hub | grep "Groq Whisper"`.
- **Task:** Dec 9 night: bug check. PC 'opens stuff randomly' = self-upgrade test runs + PC checkout stuck on `gemini/oled-alerts` (updater skips non-main); PC put back on main, tests sandboxed harder. Hub phone presence: UDP nudge + REACHABLE only, MAC follows IP. PC mic driver error no longer kills the voice loop.
- **Next (bug check):** ziad: update the hub; if the phone is still missed, check PHONE_IP/PHONE_MAC in `~/.jarvis-hub/keys.env` and `journalctl -u jarvis-hub | grep 'phone presence'` (Claude couldn't SSH in). Don't leave the PC checkout on a side branch: work in a worktree.
- **Task:** Dec 9 self-upgrade: timers say their exact end time when set/listed ([[skills-timers]], hub fixed command in [[hub-nano_hub]]). Done, tests pass; Hikari commits.
- **Task:** Dec 9: Hikari's mind ([[mind]], [[skills-mind_tools]], [[Hikari's mind]]): linked markdown notes, background think/watch tasks, idle thinker on the helper's local model, PC<->hub sync. PR open, auto-merge.
- **Next (mind):** ziad updates PC + hub; try "I have an idea: ...", "think about X in the background", "what are you thinking about", "is everything okay". Watch `[mind]` log lines; open `memory/mind` in Obsidian.
- **Task:** Dec 9: more PC + account control with permission tiers ([[brain-permissions]], [[skills-windows_control]], Gmail email_action/send_email, move_calendar_event). Done, PR open.
- **Next:** ziad: `python3.13 -m pip install psutil` on the PC, then try "snap Chrome left", "how's my battery", "restart the PC in 10 minutes" (should ask), "archive the newest Amazon email". Watch jarvis.log for `[permissions]` lines.
- **Task (other thread):** Dec 9: more autonomy ([[hub-agency]]): routine email replies to known contacts (council + 15-min cancel), follow-up drafts, voice chores, hard limits, levels, undo. Earlier: self-upgrade loop ([[skills-self_upgrade]]).
- **Next (autonomy):** watch the first real auto replies in `~/.jarvis-hub/agency.jsonl` on the Nano; tune `REPLY_PROMPT` if it drafts too much or too little.
- **Task:** Dec 9: second Nano as helper ([[hub-helper_node]], [[hub-helper_link]], `hub/HELPER.md`): local brain (llama.cpp Docker, Gemma 3 1B) when offline/free brains fail, Whisper base.en, Telegram standby. Hub free brains hedged + SambaNova/Cloudflare ([[hub-free_brains]]).
- **Next:** ziad: flash 2nd Nano, cable to main hub, run `hub/link_helper.sh` on main hub, `install_helper.sh` on helper (HELPER.md). Then check `journalctl -u jarvis-helper` and "is the helper on?". Optional keys: SAMBANOVA_API_KEY, CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID.
