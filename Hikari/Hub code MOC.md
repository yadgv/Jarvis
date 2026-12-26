---
type: moc
tags: [moc, hub]
summary: "Code that runs on the Jetson Nano room hub. See [[Room hub]]."
updated: 2026-12-26
---
# Hub code MOC

Code that runs on the Jetson Nano room hub. See [[Room hub]].

- [[hub-alerts]]: Mic off / errors right now, for the OLED alert screen and phone banner
- [[hub-agency]]: Acting on his own: routine email replies (15-min undo), follow-up drafts, voice chores; hard limits, levels, undo
- [[hub-autonomy]]: Fully on its own: unsubscribes ignored promos, adds gym/runs/email dates to his calendar at sensible times with travel blocks ([[scheduling]]; undo by voice)
- Mind: `Hub.mind` ([[mind]]): voice commands, recall in prompts, journal, thinker on the helper's local model, checks, sync with PC
- [[hub-helper_link]]: The second Nano seen from the hub: find, pair, use its local brain + speech-to-text
- [[hub-helper_node]]: Runs on the second Nano: local brain (llama.cpp), Whisper base.en, Telegram standby
- Split hub: `HUB_ROLE=camera|ai` in keys.env splits the hub over two Nanos ([[hub-nano_hub]] "Split hub", hub/HELPER.md)
- [[hub-free_brains]]: Free cloud brains for the hub, hedged requests (2nd asked after 2.5 s)
- [[hub-hub_claude]]: Claude while the PC is off (Claude Code in Docker or the API, monthly cap)
- [[hub-hub_upgrade]]: "Upgrade yourself" at the hub: to the PC, or Claude Code here if the PC stays off 3 h
- [[hub-hub_tasks]]: What the hub does on its own: activity log, 'update me' / 'I'm home' report, email watcher, calendar organizer
- [[hub-hub_telegram]]: Text Hikari on Telegram while the PC is off: the room hub answers instead
- [[hub-nano_hub]]: Hikari room hub: runs on the Jetson Nano (or a Pi) with a USB speakerphone
- [[hub-oled]]: The little 128x64 OLED on the room hub (SSD1306 or SH1106 over I2C)
- [[hub-gpu_vision]]: GPU body/hand skeletons for the camera (separate service, py3.6)
- [[hub-phone_presence]]: is he home? (iPhone arrive/leave Shortcuts, home Wi-Fi); hub quiet in the room while he's out
- [[hub-proactive]]: speaking up first (evening preview, leave-now, study nudges, why log, digest, mute)
- [[hub-mail_watch]]: bills, deadlines and packages from new emails (reminders, "where are my packages")
- [[hub-email_tasks]]: email Hikari a job ('Hikari: ...' subject or you+hikari@), answer on Telegram
- [[hub-routines]]: learns his routines and offers to automate them; follows up on "I need to ..."
- [[hub-hub_stt]]: hearing fallbacks when Groq rests (Cloudflare, Gemini, local base.en); daily Groq budget
- [[hub-backup_voice]]: natural offline voice when Fish is down
- [[hub-net_watch]]: cable/Wi-Fi back after a drop -> stop resting what failed, work again at once
- [[hub-power_guard]]: weak supply / heat -> eco or cool mode (camera, Whisper size), back to full when calm
- [[hub-offline_math]]: sums and unit conversions, offline
- [[hub-scenes]]: his own scenes (light + music), voice + app Scenes sheet
- [[hub-lockin]]: the Lock-in app at /lockin/ and 'what's left today?' (no model, no record)
- [[hub-hub_projector]]: projector + desk hand tracking on the hub's HDMI screen and camera; PC forwards with PROJECTOR_ON_HUB (Dec 16)
- [[hub-later]]: lights at a set time, alarms, 'remind me at 7' (Dec 16)
- [[hub-web_push]]: real push notifications to the iPhone app (Hub.ping pushes too)
- [[hub-hub_timers]], [[hub-hub_weather]], [[hub-hub_calendar]]: timers by voice, weather and calendar questions with no model (Dec 22)
- [[hub-widget]]: GET /widget for the Scriptable Home Screen widget / Siri
- [[hub-mute]]: mute button / 'stop listening'; phone or Telegram 'unmute'
- [[camera]]: webcam on the hub (HUB_CAMERA): desk presence when there's no LD2410C, wave = pause music / mute, room watch photos to Telegram, 'what's this?' via free vision, GET /camera/snap for the PC; wave 2 [[camera_kit]] (GET /camera/health, GET/POST /camera/kit, GET /camera/hand)
- [[hub-presence]]: LD2410C desk sensor: light off when away, OLED dim, desk time, held reminders
- Council of AIs: `Hub.council` in [[hub-nano_hub]] (engine [[council]]); PC holds it when on
- [[hub-chat_log]]: chat history for the phone app's History page and download
- [[hub-phone_api]]: Talk to Hikari from the iPhone: Siri Shortcut + home-screen web app (port 47332)
- [[hub-wifi_driver_check]]: Boot check that rebuilds the Nano's RTL8851BU Wi-Fi driver if a kernel update removed it
- [[hub-room_music]]: Music on the room hub: YouTube audio through the speaker (Apple Music has no Linux player)
- [[hub-hub_vision]]: free vision (Gemini, Groq) for the phone camera page
- [[hub-hub_search]]: search first for live facts in the hub chat brain (wave 3)
- [[deals]]: 'find me a deal on X' / 'find this' on the hub (nano_hub `_deals_cmd`): PC on = PC does it (can open tabs); PC off = hub searches, links to phone via `ping` (push + Telegram)
- [[hub-honesty]]: no fake 'Shutting down now' from the tool-less hub chat brain
