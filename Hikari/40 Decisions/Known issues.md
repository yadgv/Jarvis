---
type: issue
tags: [issue]
summary: "Open problems as of Dec 2 2026; update when fixed"
updated: 2026-12-15
---
# Known issues

Fix plan for these and the Dec 3 critiques: [[Issues and fix plan]].

- [x] Dec 15: Hikari put things on the calendar at bad times and ignored travel. Now [[scheduling]]: waking hours, buffers, prayer times, travel from saved places. Open: OSRM demo/Nominatim are free public servers (rate limits; cached); drive times have no live traffic. ziad needs to fill HOME/SCHOOL/WORK_ADDRESS and PLACES in .env.

- [x] Dec 10: hub stayed "he's out" (and so silent when he talked) after a leave Shortcut/"I'm leaving" while the phone never left the Wi-Fi: REJOIN_GAP never passed. Now a 20 min Wi-Fi stay or a wake with the phone on Wi-Fi brings him home ([[hub-phone_presence]]). If the hub never sees the phone at all: iPhone Private Wi-Fi Address = Fixed and PHONE_MAC in keys.env.
- [x] Dec 10 (PC): "still can't hear me": jarvis.log shows no STT call at all since the mic driver crash; every start says `background noise 0`, the mic sends only +-1 dither, which passed the zero-only checks. Now near-silence (peak <= 8) counts as dead: startup/runtime switch to a mic that hears and he's told. If none hears: Windows Sound > Input device / volume / privacy. [[audio-recorder]], [[mic_health]]
- [x] Dec 10: hub went deaf when Groq Whisper's free limit (~2000/day) ran out: no helper/local Whisper on the main Nano, so every turn came back empty and it said the mic may be muted. Now it says the limit + when it's back, rests longer on repeated 429s, and name-spots stop spending Groq calls. Install the helper Nano (or faster-whisper on the hub) for a real fallback. Not confirmed from logs (no hub journal access). [[hub-nano_hub]], [[audio-stt]]
- [x] Dec 9 log: "No." right after "upgrade yourself" got "Cancelled" from the model but PR 270 went up anyway (no cancel). Dec 10: real cancel ([[skills-self_upgrade]]). Still open: upgrades run on the hub (PC off) can't be cancelled.
- [x] Dec 9: "PC Hikari opens stuff randomly": the self-upgrade gate ran the test suite on the PC before #271, and the PC checkout was left on branch `gemini/oled-alerts`, so the updater (main only) never pulled #271. PC put back on `main`. Tests now also can't press keys, move the mouse/windows, lock the PC, `os.system`, or start any program except an allowlist (python, git, ...) ([[Testing]]).
- [x] Dec 9: hub didn't see the phone as home: a sleeping iPhone ignores ping and its ARP entry goes STALE; DELAY/PROBE were counted as answers. Now a UDP nudge + REACHABLE only, and PHONE_MAC follows an IP change ([[hub-phone_presence]]). Not checked on the Nano itself (no SSH from this session): if it still misses, check `PHONE_IP`/`PHONE_MAC` in keys.env and the iPhone's Private Wi-Fi Address = Fixed.
- [x] Dec 9: PC voice loop died for good on a mic driver error (`PortAudioError: There is no driver installed`) until a restart. Now [[main]] reopens the mic (retrying every 10 s) and keeps listening.
- [x] Dec 10: "make me a picture of a cute cat" got "Sorry, I can't whip up images": the PC was still on #277 (it only updated at start; pictures came in #280 minutes earlier), so the free model had no tool. Now picture requests run `make_image` directly, the prompt says he can make pictures, failures say why, and the PC takes new releases when idle ([[skills-images]], [[updater]]).
- [ ] Dec 10: Muse-parity features untested on the real PC/hub: deep research leans on DuckDuckGo (can rate-limit) and the free brains' limits; price watch fails on shops that block bots (Amazon) or render prices in JS; Pollinations' keyless images are throttled (~1 per 15 s) and may watermark (Cloudflare keys avoid it); email tasks assume Gmail adds no failing Authentication-Results to mail he sends himself. [[skills-research]] [[skills-shopping]] [[skills-images]] [[hub-email_tasks]]
- [ ] Dec 9: 6 tests fail only on the PC (pass on CI): they read his real .env/config (Brave browser, extra provider keys, Piper/Arabic STT settings, iCloud calendar). Harmless for the self-upgrade gate (it compares before/after), but tests should isolate config. [[Testing]]
- [x] Dec 9: first self-upgrade run opened a pile of browser tabs: the gate runs the whole suite on his Windows PC, where `os.startfile`/`webbrowser` are real and only `webbrowser.open` was stubbed. `tests/conftest.py` `no_windows` now stubs webbrowser open/open_new/open_new_tab, `os.startfile`, and Explorer/browser `Popen`. [[Testing]]
- [x] Dec 9: timers didn't say when they end. Fixed: set/list replies give the exact end time ([[skills-timers]], [[hub-nano_hub]]).
- [x] Dec 9: "upgrade yourself" got "can't tweak the code from here": short asks went to the local model (and could hit the answer cache) before `skills.route`. Fixed: upgrade/undo/status asks count as `hard` in `brain/llm.py`. [[skills-self_upgrade]]
- [ ] Dec 9: [[mind]] untested on the real Nano/helper: helper `/mind` speed with Gemma 3 1B (a 1B model may write weak journal summaries), sync over the home network, Obsidian edits on the PC. A thinker job holds the helper's model up to ~3 min (offline answers wait). Sync newest-wins relies on clocks; the Nano has no RTC (NTP needed). `HUB_MIND_CLOUD` defaults on: journals may go to free cloud brains.
- [ ] Dec 9: new PC control ([[skills-windows_control]]) untested on the real PC: window focus can be refused by Windows' foreground lock; Wi-Fi/Bluetooth uses the WinRT Radios PowerShell script (may need Settings > Privacy > Radios allowed); winget must be installed; needs `pip install psutil`. Gmail `email_action`/`send_email` and `move_calendar_event` untested on his real accounts.

- [ ] Dec 9: helper Nano untested on hardware. Risks: llama.cpp's arm64 Docker image may not run on the Nano's Cortex-A57 (install says so and the helper still does STT/standby); faster-whisper base.en speed on the Nano unknown (~3-6 s per sentence expected); Gemma 1B answers are short and simple. SambaNova/Cloudflare ids from their docs, untested with keys. [[hub-helper_node]]
- [ ] Dec 8: self-upgrade untested end to end on the PC (needs `claude` and `gh` signed in) and hub (needs install_claude_hub.sh re-run + `HUB_GITHUB_TOKEN`). The PC test gate runs the whole suite twice per run (baseline + after), a few minutes. Hub upgrades skip local tests (CI only). The hub runs Claude Code in Docker as his uid with HOME=/tmp: untested on JetPack. [[skills-self_upgrade]] [[hub-hub_upgrade]]
- [ ] Dec 8: NVIDIA/Z.ai/Cohere model ids are from their docs, untested with keys (a 404 skips to the next model). Council votes on autonomy add ~3 free calls per decision.
- [ ] Dec 8: council of AIs untested with real keys; a council takes ~10-25 s. When the hub forwards a council to the PC, the phone History shows the verdict but not the full debate (PC's `memory/council.jsonl` has it). [[council]]
- [ ] Dec 8: hub autonomy (auto-unsubscribe, gym/run + email items on calendar) untested on the real inbox/calendar. Default habit days/times are guesses; ziad can change them in `~/.jarvis-hub/habits.json` or say "stop adding gym". [[hub-autonomy]]

- [ ] Dec 7: voice recognition upgrade (cloud large Whisper first, Cohere Arabic). Needs ziad: free Cohere key in `.env` as `COHERE_API_KEY` (optional, Arabic only), then update PC + hub. Not checked against his logs (PC offline). Each PC request now uses Groq STT quota (free: 2000 requests / 8 audio-hours a day, shared with the hub). [[audio-stt]]

- [ ] Phone presence (Dec 7): needs ziad's one-time Shortcut/Wi-Fi setup (`hub/PHONE.md` step 5). While out, every hub wake costs one Groq STT call to listen for "I'm home". [[hub-phone_presence]]
- [ ] Dec 7: 'he takes longer to think'. Fixed what the code showed (1.2 s PC-claim wait on every hub wake, Groq Whisper 429 retries, 4 s judge); not confirmed from logs (PC offline, no hub journal). Check the phone Stats page stage times (stt / think / first audio) to see which stage is slow. [[hub-nano_hub]]

- [x] Dec 5 hub log: every Gmail check failed with "unexpected keyword argument 'timeout'" (IMAP4_SSL timeout= is 3.9+, Nano is 3.8). Fixed with `hub_tasks.open_imap`; CI now connects to Gmail on 3.8. [[hub-hub_tasks]]
- [ ] Hub short-word spotter hears TV/background as words (Whisper hallucinations in other languages, "you", ".") and hit Groq Whisper 429s. Dec 5: capped at 8 transcriptions a minute; Dec 10: 6/min + 60/hour, none while Groq is rate-limited; a real "Hikari" during heavy TV can be missed for up to a minute ("Hey Jarvis" still works). [[hub-nano_hub]]

- [x] Dec 3 hub log: 'make a new folder' looped on "which project?", the yes ran think_hard, the hub invented build progress, a Groq 429 mid-reply lost the answer, and the hub heard the PC's "I've updated myself" as ziad (fixed Dec 3). [[skills-claude_code]], [[audio-echo]]
- [x] Hub: 'yes' to a notes app ran a stale think-hard question; cut-off 'ask Claude to make me a' was sent to Claude (fixed Dec 2). [[skills-claude_code]]
- [x] PC ↔ hub pairing works (PC log Dec 1: paired with 'ziad-desktop'). Hub syncs keys from the PC right after each update/restart, then every 6 h. [[room_hub]], [[hub-nano_hub]]
- [x] Hub can't read Gmail (fixed Dec 3): the PC password works, but an old Nano `keys.env` copy overrode the PC-sent keys. Now PC keys win; keys.env only fills gaps. "I'm home" no longer repeats the failure. [[hub-hub_tasks]]
- [x] Dec 3 review: pytest overwrote the real conversation history; unpinned requirements; silent excepts hid save/key-fetch failures (fixed Dec 3). [[Testing]]
- [ ] ~80 silent `except: pass` remain (mostly best-effort UI/cleanup); convert to [[quiet]] when touching a file. `HIKARI_DEBUG=1` prints the converted ones.
- [ ] Govee H6004 doesn't answer LAN scan; needs `GOVEE_API_KEY` (cloud). [[Govee bulb]]
- [ ] Nano Bluetooth hci0 up but can't scan. [[Jetson Nano]]
- [x] Screen tasks need Claude, so they stall until ziad approves the paid call (seen in log Dec 1). Dec 3: times out after 60 s with a phone note; "yes for the next hour" skips repeat asks. [[skills-computer]], [[brain-paid]]
- [ ] Dec 1: hub went silent and deaf (Whisper heard only "you"/"."): speakerphone likely muted or at 0% in PulseAudio. Hub now unmutes + sets 100% at start; OLED redraws only on change at low priority. Dec 3: [[mic_health]] re-unmutes and says so if it happens while running. Waiting on ziad to confirm. [[hub-nano_hub]], [[hub-oled]]
- [x] Phone app step 2 (web app) built, PR #181. [[Phone app]]
- [x] Phone web app icon is SVG; iOS needs a PNG apple-touch-icon for Add to Home Screen (done: icon-180.png is served and linked). [[hub-phone_api]]

- [ ] OneDrive Documents refuses Python writes on ziad's PC (Errno 2); 3D parts fall back to `~/Jarvis 3D`. Likely Windows Controlled Folder Access: allow python.exe there to keep them in Documents. [[skills-cad]]
- [ ] Dec 1-2: PC default mic reads pure silence (level 0) and sometimes 'no driver installed' (MME error 6); check_mic now switches to a mic that hears; Dec 3: also at runtime via [[mic_health]]. [[audio-recorder]]

Daily log review runs at 9 PM in its own thread.
- [ ] Dec 14: ziad says the hub hasn't heard him for a while; also asked about current drain. Hub up at 10.0.0.45 (was .212; ziad-desktop.local no longer resolves) but Claude can't SSH in (key made on the PC, not yet in the hub's authorized_keys; Claude won't type the password). Added [[hub-health]]: after the hub updates, read `[hub health]` lines / `memory/hub_health.json` on the PC for mic, Whisper and power.
- [ ] Dec 8: false name wakes ('Nour.' from noise/TV/calls) fixed with a second no-hint reading + a check on what follows; watch jarvis.log for `without the hint` lines. If real 'Nour' calls get dropped, loosen `_NOT_NAMES`/ratio in audio/wakeword.py. Mute button needs ziad to wire it (pin 7 + 17, 10k to GND) and set HUB_MUTE_GPIO=216. [[audio-wakeword]], [[hub-mute]]
- [ ] Dec 2: hub follow-up window + talking-to-me check untested on the Nano; ziad to try a back-and-forth and someone talking nearby. [[hub-nano_hub]]
- [ ] Dec 5: desk sensor ([[hub-presence]]) untested on the Nano; ziad to wire it (pins 2/6/8/10), run `sudo systemctl disable --now nvgetty`, and check the log says "presence sensor on /dev/ttyTHS1". Range may reach the bed: set `HUB_PRESENCE_MAX_CM` if so.
- [ ] Persona v2 not yet checked live: the cloud can't reach Groq; ziad to say if Hikari sounds human now.
- [x] Dec 2: Stats page said PC off while it was on (one 1 s ping miss flipped it). Fixed: 2 misses + 2.5 s timeout. Note: the Nano only picks up merges after the 3 AM update, "Hikari, update yourself", or a restart after pull.
- [ ] Dec 2: GitHub Actions sometimes never starts on a PR (PR #203 got no pull_request run). Check `actions/runs?head_sha=` before waiting; a new real commit starts it.
- [ ] Dec 5: Gemini via the PC bridge is blocked by Claude auto-mode on the PC (sending repo files to an outside service). Fix: allow `mcp__gemini-cli__ask-gemini` in the PC's `.claude/settings.json` permissions.allow. [[Claude and Gemini]]
- Hub Piper backup: untested on the Nano (JetPack 4, glibc 2.27). install_nano.sh removes it if it doesn't run; then espeak-ng is still the backup. Arabic replies use espeak-ng `ar` when Fish is down.
- [ ] Dec 5: hub 'Welcome back' said Gmail unreachable + 'did 5 things' (Groq failed too, so likely network/Groq outage), then stopped responding. Fixed likely causes (self-wake on own debrief voice, overlapping speech, dead desk thread); root cause unconfirmed without the Nano journal.
- [x] Dec 5: Groq refused open_website with search=null ("open YouTube on my third monitor"). Fixed: search may be null.
- [ ] Dec 5: Windows OCR fails with "TypeError: Invalid parameter count" (skills/sight.py ocr_image), so read_screen read nothing. Likely a winrt package version change on the PC; needs checking on Windows.
- [x] Dec 5: PC and room hub both answered the same wake. Fixed Dec 7: PC sends a wake claim to the hub, hub stays quiet. [[room_hub]], [[hub-nano_hub]]
- [x] Dec 7: hub heard requests late, then kept answering for a while (arecord backlog replayed old speech and its own voice). Fixed: mic reader thread caps backlog at 2 s, flush after every reply. [[hub-nano_hub]]
- [x] Hub Claude installed Dec 8 (Docker, ~10 s per answer).
- [ ] Dec 8: proactive hub features (nudges, leave-now, mail watch, routines, health) untested on the Nano; vague event places may geocode wrong (OSM). Check the first week of nudges in the log review. [[hub-proactive]]
- [x] Dec 7: local llama3.2 took 47 s on "Thank you" (cold start). Fixed: 12 s first-word timeout, then cloud.
- [x] Dec 7: phone "send this to my PC" notes: use_computer refused 3x, model said "saved" anyway. Fixed: refusal says nothing was saved and to call make_file.
- [ ] Dec 6-7: hub Whisper turns room chatter into Spanish/Russian/Japanese/Portuguese lines and Hikari answers them. Welcome-back said "Digital Systems practical at 3 pm" when today's calendar had only swim and Tajweed (stale from an earlier day).
- [x] Dec 10: "Yes" to "shut down the PC?" was refused (re-ask reset the held question), then the model said "shutting down" twice. Fixed in permissions.gate.
- [x] Dec 10: hub "pause the video on my PC" -> model said "Paused it" with no tool, four times. Fixed: quick media command.
- [ ] Dec 10: "add images to the presentation" -> "pulling in images now" with no tool call (false promise). "Loop the video" has no tool.
- [ ] Dec 11: webcam untested on real hardware. Wave thresholds (Wave swing 0.06, 3 turns) and person detection at desk distance need tuning on ziad's C510; HOG/Haar may miss a person far from the camera. Opening the camera on the Nano with pip OpenCV untested.
- [ ] Dec 11: hub camera "doesn't turn on" (ziad). Likely no OpenCV (nightly update doesn't pip install) or the hub was still on an older release. Now: hub installs OpenCV itself, 'camera check' says why, install_nano.sh adds the video group. Fixed 03:27 (works).  Dec 11 03:16: OpenCV 4.8.1 + video0 present, open failed. Now tries V4L2/MJPG/YUYV/other nodes, no double open; 'camera check' lists what it tried.
- [ ] Dec 11 03:38: ziad: "there's an error with the camera" after the fast preview/skeleton (#289), no details. Loop/preview now can't die on an error and the page shows it (safe mode 10 min). Need the page text or `journalctl -u jarvis-hub -n 80 --no-pager | grep -i cam`.
- [x] Dec 11: hub journal flooded by OpenCV 'can't open camera by index' for /dev/video0 every second (camera is /dev/video3; preview opened it per frame) + BrokenPipe in phone_api. Fixed: auto-found node saved, backoff, silent OpenCV, preview never opens, broken pipe ignored.
- [x] Dec 11: wave muted at random. Now off by default; opt-in hand control needs an open hand held still 1.5 s; reason logged. Skin-colour detection may need tuning under warm light.
- [ ] Dec 11 00:27 Nano: GPU build failed at 87% linking the py2.7 bindings (-lnpymath). Fixed: 3.6 bindings only. Then 3.6 failed the same (-L not passed on): fixed with NumPy core/lib on the linker path. Waiting on a re-run.
- [x] Dec 11: first GPU install finished fast and still said OpenCV; cause unconfirmed (no log). Likely the shallow-submodule clone or a sudo prompt in the build failing quietly. Now background build + status file + log.
- [ ] Dec 11: GPU vision (jetson-inference build, poseNet fps/RAM on the 2 GB Nano) untested on hardware; build may fail on a full SD card or without swap. Then the hub just stays on OpenCV.
- [ ] Dec 11: camera only worked after unplug/replug. Now: clean release on stop, USB autosuspend off, automatic USB port reset when stuck. Needs install_nano.sh re-run once (udev rule). Unconfirmed on hardware.
- [ ] Dec 11: hub muted 'randomly'. Likely false camera waves (now opt-in hand control, #294) or a floating mute-button pin (no 10k pull-down); both fixed, cause not confirmed (no hub journal). If it recurs: `journalctl -u jarvis-hub | grep 'mute:'` shows who muted it. [[hub-mute]], [[hub-nano_hub]]
- [ ] Dec 11: hub hearing fallbacks (Cloudflare/Gemini/local base.en) not yet tried on the Nano; base.en speed/RAM unmeasured there (log line `local Whisper base.en: Xs`). Re-run install_nano.sh for base.en. [[hub-hub_stt]]
- [x] Dec 11: "send this link" + "I just copied it" sent the page title, not the URL. Fixed: send_to_phone checks the clipboard.
- [ ] Dec 11-13: hub "Pc off" -> "Shutting down now." with no pc_power call (pc_power was offered). Yes-to-confirm now works (#283 verified). Mic: WDM-KS "Blocking API not supported" crash once, plus a pure-silence spell.
- [x] Dec 14: mic switch picked "PC Speaker" (WDM-KS), voice loop crashed ("Blocking API not supported yet") and Hikari never listened. Fixed in recorder.check_mic. The laptop mic itself still sometimes reads pure silence at startup (Windows side).
