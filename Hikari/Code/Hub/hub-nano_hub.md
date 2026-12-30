---
type: code
area: hub
path: hub/nano_hub.py
summary: "Hikari room hub: runs on the Jetson Nano (or a Pi) with a USB speakerphone"
aliases: [nano_hub.py]
tags: [code, hub]
updated: 2026-12-30
---
# hub/nano_hub.py

Dec 8: after a bare-name wake the first sentence goes through `woke_for_me` (rules, then free Groq yes/no with `WAKE_JUDGE_PROMPT`); mute via [[hub-mute]] (wake loop skips everything while muted; `answer()` handles mute/unmute from voice, phone, Telegram).

Hikari room hub: runs on the Jetson Nano (or a Pi) with a USB speakerphone.

## Docstring (more)
1. Listens for "Hikari" or "Nour" said on its own (short word, checked by Whisper; `SpotBudget` caps that at 6 a minute, 60 an hour in the cloud (then the local Whisper only; until Dec 21 it went deaf to his name instead), and `transcribe(spot=True)` never calls Groq while it is rate-limited, so TV chatter doesn't burn the Groq Whisper quota) or "Hey Jarvis" (openWakeWord).
     A short phrase (up to 4 s, between pauses) that starts or ends with his name is run straight away:
     "good morning, Hikari" runs the good morning routine. He answers his name with just "Sir?" / "Yes, sir?".
  2. Records what you say and turns it into text (Groq's free Whisper; the
     small local Whisper when the internet is down, if it's installed).
  3. Answers:
       PC Hikari is on   -> the PC answers (all its tools, memory and music)
       PC is off         -> the free cloud brains (keys copied from the PC when they paired; never Claude)
       "think hard"       -> PC on: Claude Code on the PC (asks first); PC off: free brain, says it can't use Claude
       no internet       -> fixed commands only (time, date, timers, the Govee light)

Dec 9: a fixed-command timer reply also says its exact end time ("Timer set for 5 minutes, sir. It ends at 9:10 AM.").
     "Lights on/off", "dim the light to 30", "make the light blue" are always done right
     here (govee.py), with no brain, whether the PC is on or not.
  4. Speaks the reply (Fish Audio, the same Hikari voice, tried twice; short replies (<=80 chars) kept in
     ~/.jarvis-hub/phrases and replayed with no Fish call; if Fish is down: Piper en_GB-alan (~/.jarvis-hub/piper,
     from install_nano.sh) else espeak-ng. Back-off: key/credits 30 min, blips 1, 2, 4... up to 10 min).

Kept to Python 3.8 (Ubuntu 18.04 on the Nano). Settings: ~/.jarvis-hub/hub.json
and these environment variables (all optional):
  HUB_MIC, HUB_SPEAKER   ALSA devices, e.g. plughw:CARD=EMEET  (default: the first EMEET/USB card)
  HUB_PC                 the PC's address, if finding it on the network doesn't work
  HUB_WAKE_THRESHOLD     0.5 (lower = wakes more easily)

## Public names
- `log`
- `load_state`
- `save_state`
- `fish_settings`
- `phrase_path`, `piper_pcm` (phrase cache / Piper backup voice)
- `PC` (class)
- `duration`
- `fixed_command`
- `prayer_times`
- `prayer_answer`
- `config_calendar_urls`
- `_icloud`, `icloud_add` (add one event via CalDAV), `week_events` (events with start/end, used by calendar_note and the organizer)
- `icloud_events`
- `calendar_note`
- `email_note`
- `env_keys` (keys.env only fills gaps: the PC-sent keys win, see `FreeBrain.keys`)
- `split_commands`
- `which_macro` (`DADDY_HOME`: "wake up, daddy's home" runs the home routine with no name needed)
- `FreeBrain` (class)
- `online`
- `find_card`
- `pulse_devices`
- `devices`
- `Mic` (class)
- `loudness`
- `record`
- `to_wav`

## Lines
1267

Dec 15: `FreeBrain.think` adds up to 4 matching lessons (state `lessons`, synced from the PC) to the system prompt.

Part of [[Room hub]]

## Conversations (Dec 2)
After every reply he keeps listening `HUB_FOLLOW_UP` seconds (default 8) and answers follow-ups without his name, until it goes quiet or "that's all". Each follow-up passes `talking_to_me()`: free rules first (his name, answering his question, "and/also/what about..."), else a one-word yes/no from Groq `llama-3.1-8b-instant` (`_judge`); no key/offline: short phrases count. Chatter to others is skipped without stretching the window. Free-brain history: last 10 turns, cleared after 5 min quiet.

Dec 2 (later): `PERSONA` in the free-brain prompt; facts from the PC (`state["facts"]`) matched by `relevant_facts()` (max 8) go in the prompt; `Hub.answer` logs requests it answered itself to `requests.jsonl`; `Hub.stats()` merges hub + PC logs for the phone.

Dec 2 fix: `invites_answer()` (ends with "?" or suggestion words like "instead", "shall I") keeps the window open 2x and counts the next thing said as for him. Echo check now needs 5+ words in a row from his reply, so "set it for 7" after a suggestion is heard.
Dec 2 (more stats): `Hub.stats()` adds `live` from `Hub.live()`: hub uptime (`self.started`), PC online (cached `pc.is_up`), running timers, song playing, and `_device_health()` (temp, memory %, disk free, load from /proc and /sys). No network calls.
Dec 2 (live): `phone_api.start(..., live=self.live)`; `Hub._pc_entries()` caches the PC's request log for 15 s so frequent /stats polls don't hammer the PC.
Dec 2 (PC status): `PC.check()` marks the PC off only after 2 missed pings in a row (ping timeout 1 s → 2.5 s); a good `PC.ask` marks it on. `Hub.live()` adds `pc_seen_s` and `version` (git tag, read once).
Dec 2 (heartbeat): `PC.heard_from(token, ip)` takes PC Hikari's heartbeat, follows it to a new IP, and keeps it 'on' for 40 s; `PC.reason` says why it's off (no answer from ip:port, not found on the network...). `live()` adds `pc_reason`, `pc_addr`.

Dec 3: an `ignored` reply from the PC (it heard the PC's own voice) is not spoken; the hub keeps listening.
Dec 3: per-stage timings + tool kinds (lights, music, fixed, chat, calendar, report, update) in its stats lines. `_converse` sets `turn_marks`; `answer()` holds the line until `Voice.on_start` → `spoke()` when the first audio plays.
Dec 3: [[mic_health]] check on every mic chunk and each first turn after a wake; `mic_problem()` unmutes, restarts arecord, says so once an hour.
Dec 3: fixed_command skips "time in <place>"; hub phrases in `tests/phrases.txt`.
Dec 3: nightly update uses `SOAK` (24 h) and `backup_dir=HUB_DIR`; `sd_notify` / `watchdog_ping` (every 10 s from `Mic.read`) for the service's `WatchdogSec=300`; `on_start(healthy_after=600)`.
Dec 3: PERSONA reads the shared `persona/persona.txt`; SYSTEM ends with `persona/reminder.txt` ([[Persona]]).
Dec 3: fixed_command's time/date/hello come from [[quick_replies]].
Dec 5: [[hub-presence]] wired in: `Hub.desk` (light, speak, Telegram ping, `oled.presence`), `WakeGate` around `model.predict`, `manual_light` in `_local` / `macro`, `fixed_command(remind=)` + `reminder_text()` ("Sir, a reminder: call mom."), `stats()['desk']`, `live()['desk']`. keys.env HUB_PRESENCE*/LIGHTS_AWAY/SCREEN_/EMPTY are read at start.
- Dec 5: `Voice.say` is one-at-a-time (class `lock`); `busy()` is true while talking from any thread + 1 s, and the wake loop skips the wake model/name spotter then (the desk welcome/debrief no longer wakes it on its own voice).

Dec 7: `Mic` reads arecord in a thread (max 2 s backlog, `flush()`, `lag()`); converse flushes after "Sir?" and each reply. `PC.claimed(wait)` + `heard_from(..., woke=True)`: the hub stays quiet for a wake PC Hikari claimed.

Dec 7 (phone presence): `Hub.phone` ([[hub-phone_presence]]); `Hub._gated()` keeps the room quiet while he is out unless he says "I'm home"; `Hub._remind()` sends due reminders to Telegram while out; "home"/"leaving" routines set presence; `phone` in `live()`; `FreeBrain.where` adds home/out to the prompt.
Dec 7 (speed): `Hub.claim_wait()` waits the 1.2 s for the PC's claim only when the desk sensor says he may be at the desk (or there's no sensor); Groq Whisper 429 rests Groq (retry-after, 10-600 s) and uses local faster-whisper if installed; talking-to-me judge timeout 2.5 s (was 4).

STT (Dec 7): Groq `whisper-large-v3` (key `HUB_STT_MODEL` overrides), Arabic re-heard by Cohere when `COHERE_API_KEY` is in keys (paired from the PC), local `tiny.en` offline.
Dec 8: `Hub.answer(text, src="voice")` also writes every turn to `~/.jarvis-hub/chat.jsonl` ([[hub-chat_log]]); phone passes `phone`, Telegram `telegram`. `history_for(days, query)` feeds `/history`. `stats()` adds `prev`.

Dec 8: "think hard / ask Claude" with the PC off now asks Claude via [[hub-hub_claude]] (falls back to the free brain and says why).
Dec 8: "ask the council ..." -> `Hub.council` (PC holds it when up; else [[council]] here, Claude chairs only on "with Claude"); full debate saved as chat `detail`.

Dec 8 (key sync on update): `PC.refresh_keys` is forced once per process start (`keys_synced`), so an update/install_nano.sh/reboot pulls the PC's free keys at first contact, then every 6 h. `PAID_KEYS` (Claude) are dropped even if sent; only key names are logged.
Dec 8: "upgrade yourself"/"undo the last upgrade" go to [[hub-hub_upgrade]] (before UPDATE_ASK, which no longer matches "upgrade yourself"); `PC.heard_from(news=)` puts the PC's self-upgrade news in the activity log.

Dec 10 (Groq Whisper limit): `transcribe()` order Groq → helper Nano → local faster-whisper; 429 rest doubles per 429 in a row (max 1 h, `stt_back_at()`), OLED/phone alert "Hearing limit (Groq)". If nothing could transcribe, `_stt_down` is set and `converse` calls `Hub.stt_problem()` (says the limit + back-at time, at most every 30 min) instead of counting a "deaf mic" turn.

Webcam (Dec 11): `self.eye` ([[camera]]) with HUB_CAMERA; `_camera_cmd` runs right after mute in `answer()`; `camera_snap` serves GET /camera/snap ([[hub-phone_api]]) for the PC.

Dec 11: `transcribe()` order Groq → Cloudflare → helper → Gemini (not spots) → local base.en/tiny.en, see [[hub-hub_stt]]; vocab prompt on requests only. Mute changes logged with the reason.
Dec 15: `_camera_photo`, `_camera_ask` (free vision via [[hub-hub_vision]]), `_camera_event` (in-memory last 20 camera events, words only: desk arrive/leave, hand control, room watch, photos, looks) shown as "Recent" via `/camera/stats` `events`. `_camera_switch` takes `nudge` (break nudge minutes).
- Dec 16: light commands with a time go to `light_later` first ([[hub-later]]); alarms / 'remind me at' in `fixed_command`; `cancel_timer` + `POST /timers`.

## Split hub (HUB_ROLE, Dec 16)
`HUB_ROLE` in keys.env: `all` (default), `camera` (`_run_camera`: no mic/wake loop, eye + projector + phone API; `phone_api.PROXY` passes non-camera requests to the AI Nano; `voice.say`, hand control and gesture answers go to it via `_peer`; Telegram only while PC and AI Nano are off), `ai` (camera off; camera/projector/deal sentences go to the camera Nano as `{"cam": text}`). Route `PC POST /peer` (`_from_peer`, helper token). OLED + desk sensor run on the camera Nano; the AI Nano mirrors `oled.show` there (`{"oled": [state, text]}`). Dec 17: A sends desk readings to B each second (`{"desk": [...]}`, `_desk_to_peer`), so B runs the desk logic (A's `desk.tick` only while B is down) and mirrors `oled.presence` back (`{"screen"}`); B behind NAT asks A for the Govee LAN IP (`{"govee_ip"}`) and the phone Wi-Fi look (`{"phone_wifi"}`, `PhonePresence.probe`); B tells A home/away (`{"phone"}`). install_nano.sh skips GPU vision with `HUB_ROLE=ai`. shortcut: no song line on the OLED. Other Nano down = 30 s rest, then done locally. Dec 18: hand control on the camera Nano pauses music there (it plays there since #344), else sends `{"wave"}` to B for mute. Setup: hub/HELPER.md "Split hub". Test: tests/test_phone_api.py split hub. Dec 21: the link never worked (helper service never ran on B, so A had no peer address and `/peer` no token). Now A finds B on the cable (`_cable_peer`: dnsmasq lease, else `ip neigh` 10.42.x; `HUB_PEER` overrides) and `/peer` uses `_peer_token` (helper token, else the shared phone token). Both Nanos must have the same `phone_token` and `hub.json` (PC pairing); A's were copied to B on Dec 21. Camera sentences from B set `tools/src/detail` first (500 before). Groq Whisper: on large-v3 429, turbo (own quota, real requests only) before Groq counts as limited (`_turbo_rest`).

- Dec 17 projector speaker: `pulse_devices` picks EMEET > USB > HDMI sink (`HUB_SINK` forces one), switches the Nano's HDA card to `output:hdmi-stereo` when it has no HDMI sink (`hdmi_profile`), and sets it as default. Split hub: the AI Nano's room_music calls (`MUSIC_CALLS`) go to the camera Nano as `{"music": [name, arg]}` (`_music_to_peer` / `_music_cmd`) so songs play from the projector speaker; non-music words never cross the cable (`MUSIC_WORDS`); A down or `HUB_MUSIC_HERE=1` = plays on B. `WALL_*` keys.env lines reach the camera Nano's env (wall video sound). Test: tests/test_hub_projector_audio.py.

- Dec 17 optimizing: local Whisper keeps one model in RAM (tiny.en and base.en used to both stay loaded); name spots use whichever is loaded. Wake loop works out loudness once per chunk.

- Dec 17: `_early_role()` reads HUB_ROLE before `import camera` (AI Nano: no OpenCV); `env_keys()` cached by file mtime/size; `_ring` naps until due (max 30 s).

Dec 21 (later): the wake/follow-up yes-no judge (`JUDGE`) used the retired `llama-3.1-8b-instant` (404 'choices'), so `woke_for_me` always fell back to yes and TV talk woke him. Now `openai/gpt-oss-20b`, `reasoning_effort: low`, 64 tokens; tested live on B: a TV line -> no, a request -> yes.

Dec 22: `PC POST /camera/do` (`_camera_from_pc`) runs a camera sentence for the PC; the camera page's Recent list only gets desk arrivals/departures when they change (it was filled 4x a second).
Dec 22: `SpotEar` hears short phrases on its own thread, so the wake loop keeps listening (it used to stop up to 13 s per phrase and drop the audio: 387 `mic: fell behind` in a week). Only the newest phrase waits; answers older than 12 s are dropped. `transcribe()` = `_hear()` + [[mishears]]. An empty answer from the yes/no judge counts as "don't know", not no ("What time is it?" was dropped as not for him).
Dec 22: `_peer` pings the other Nano (4 s) before any call that may wait over 5 s, unless it answered in the last 5 s: a hung Nano made every sentence wait 90 s.

Dec 22: `JUDGE_PROMPT` reworded: the old one said no to "Can you see my hand?" as a follow-up; the new one got all 6 test requests right and 1 of 8 bits of chatter wrong (3 of those weren't answered, Groq was busy). Its `max_tokens` is 200: Groq counts the whole reserve against its per-minute limit.
Dec 26: `Hub.private` / `answer` handle Lock-in app phrases before anything else and record nothing; `Voice.say(private=True)` ([[hub-lockin]]).

Dec 27, follow-ups: after a question of his, only a clear short answer (`ANSWER`: yes/no, a time, "the second one") or a request (`REQUEST`) passes without a check; the rest goes to the yes/no model with the stricter `ANSWER_PROMPT`. "and/wait/actually..." passes only with something request-like behind it. "That's all" always ends the chat. When the check can't answer (429, offline), only request-like phrases count (after a question: up to 8 words).

Dec 27, no internet: `offline()` is set by [[hub-net_watch]] (`_net_down`) or `note_drop()` after a failed connection; then STT, Fish and the check skip the cloud. After 5 s offline `_warm_up` loads [[hub-backup_voice]] and the local Whisper (if 350 MB is free). `Voice._piper` speaks sentence by sentence. Measured on B: base.en 5.3 s with 3 cores, 4.1 s with 4; tiny.en 2.1 s but it mishears more (kept for spots/eco). Don't cut Whisper's 30 s window to save time: it repeats words.

Dec 30, "Hey Jarvis" false wakes (games and calls set the wake model off; 3 of 4 wakes that day): the wake logs its score, `heard_call` reads the last 2 s (PC GPU, else Groq large-v3, then turbo: room noise uses turbo's day up; max 1.2 s) and `sounds_like_call` looks for anything like Jarvis or his names. Not a call: no "Sir?", he listens quietly (`converse(sure=False)`). After every model wake the first sentence goes through `woke_for_me`, like after a bare name; request-like phrases ("lights on") pass with no check. Can't tell (offline, slow): counts as called.
