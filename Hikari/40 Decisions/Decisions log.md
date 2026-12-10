---
type: decision
tags: [decision, log]
summary: "Dated list of product decisions ziad made; check before changing behaviour"
updated: 2026-12-10
---
# Decisions log

| Date | Decision |
|---|---|
| 2026-11-25 | Keep the hard-coded Fish Audio key in config.py; don't flag it |
| 2026-11-25 | Claude is the LAST resort; free models first ([[Cost first]]) |
| 2026-11-26 | Ask before every paid Claude call |
| 2026-11-26 | Keep iCloud calendar link in the repo |
| 2026-11-26 | Canvas via own browser sign-in (no API tokens allowed at school) |
| 2026-11-27 | Port to Jetson Nano room hub; Pi 4 = LEDs, Pi 3 = watchdog |
| 2026-11-27 | Whiteboard animations dropped; don't revisit |
| 2026-11-30 | Game mode only when asked or confirmed |
| 2026-11-30 | Wake reply "Yes, sir?" instead of a ding |
| 2026-11-30 | Rename to Hikari (EN) / Nour (AR), auto language switch |
| 2026-11-30 | PC auto-updates on start; Nano nightly 3 AM + "update yourself" |
| 2026-11-30 | "Shut off music" on hub also kills Chromium |
| 2026-12-01 | Phone app = Siri Shortcut + web app via hub API (no native app) |
| 2026-12-01 | 3D edits overwrite the part's file (no "(2)" copies) |
| 2026-12-01 | PC owns the Telegram bot; hub backs off exponentially on Conflict |
| 2026-12-01 | Background jobs: no model call to say "on it" or to announce a plain result (saves free-tier calls) |
| 2026-12-01 | Claude and Gemini share the repo: GEMINI.md/AGENTS.md mirror CLAUDE.md; [[Handoff]] note passes work ([[Claude and Gemini]]) |
| 2026-12-01 | Wake replies only "Sir?" / "Yes, sir?" (PC and hub); hub runs a short command said before his name ("good morning, Hikari") |
| 2026-12-02 | Dec 1-2: iPhone app = Siri Shortcut + home-screen web app via hub phone API (PR #174, #181; #181 written by Gemini) |
| Standing | PRs auto-merge once checks pass; replies to ziad brief |
| 2026-12-02 | Hub keeps listening 8 s after every reply; follow-ups checked by free rules then Groq 8B yes/no (no local model yet). Plan: [[Smarter Hikari]] |
| 2026-12-02 | Personality: one-line pushback then obey; hub gets PC facts; Stats page lives in the phone web app (hub merges hub + PC logs) |
| 2026-12-02 | Human-like persona (config.PERSONA + hub PERSONA): friend not assistant, reacts first, opinions, light teasing, banned stock lines (also filtered in llm._canned), kind when he's upset, honest it's an AI. Fillers vary at random after 2.5 s. Wake replies unchanged ("Sir?", "Yes, sir?") |
| 2026-12-02 | Persona v2 (ziad felt no difference): local Ollama model now uses config.PERSONA (it answered chit-chat with the old butler prompt); persona has 3 tone examples and PERSONA_REMINDER at the end of the prompt; stiff openers (Understood, Certainly) cut by llm._humanize; answer cache keyed by persona |
| 2026-12-02 | After a suggestion he asks which Ziad wants and keeps listening (2x follow-up window); echo check needs 5+ words in a row from his reply |
| 2026-12-02 | Hub runs tasks on its own (plan: activity log + email watcher first, then calendar suggest-then-confirm, then iMessage via iPhone Shortcut). Free Groq only; email sorted from sender/subject/first lines; log keeps one-line summaries; never sends or deletes mail |
| 2026-12-02 | Hikari suggests upgrades to himself weekly (Sun 8 PM, PC, free models only, never Claude): max 5 ideas to [[Suggestions]], top 3 to Telegram, 'yes N'/'no N' sets status; 'yes' only marks it, building needs a Claude thread |
| 2026-12-02 | Hub calendar organizer: rules not a model; flags overlaps and offers study blocks before deadlines; adds only after his yes, never moves or deletes. iPhone Shortcut message forwarding dropped (ziad) |
| 2026-12-02 | 'Think hard' mode: hard questions go to Claude Code (`claude -p`) on his Claude subscription, never the API key; asks first like all paid calls; hub gets it by forwarding to the PC, PC off = free brain + says so |
| 2026-12-02 | 'Think hard' is routed in code (skills.route), not left to the model: Groq answered it directly on the hub |
| 2026-12-02 | Think-hard yes is handled in code, never by the model: Groq rewrote the question every retry and looped; Claude's answer is spoken directly |
| 2026-12-02 | Only one thing waits for his yes (newest wins; new requests drop it). 'Ask Claude to build/make X' goes to Claude Code (plan_new_app), never think_hard; cut-off requests are asked about, not sent |
| 2026-12-02 | Hikari (English) Fish voice changed to 536d3a5e000945adb7038665781a4aca (old one sounded robotic); old id kept as VOICES["old"]. Nour Arabic voice unchanged. FISH_MODEL already s2.1-pro-free |
| 2026-12-02 | Stats page live status uses only cheap local reads (no network calls); no new data collection beyond the existing request log |
| 2026-12-02 | Stats page is near-live by polling (/live every 3 s, /stats every 10 s), not SSE: simpler on the py3.8 hub's threaded HTTP server |
| 2026-12-02 | PC Hikari sends a heartbeat to the hub (outbound, so Windows firewall can't block it); hub trusts a heartbeat for 40 s before falling back to its own pings |
| 2026-12-02 | Phone app looks like PC Hikari: same dot orb (orb.js port of gui.py Orb) and dark background |
| 2026-12-02 | Ultron/JARVIS look for all GUIs: black + amber/gold ramp, HUD frame lines, mono labels ([[theme]]). Orb = dot/fragment shell, broken glowing rim, gyro-ring core, HUD arcs. Saved copies of the old default colours migrate to the new ones; custom colours stay |
| 2026-12-02 | Whiteboard, workspace, 3D viewer, HUD recolour and pointer moved from cyan to the amber theme; diagram signal colours (wires, green start/end) keep their meaning |
| 2026-12-02 | Theme colour changed from amber to ziad's violet 148,0,211 (#9400d3) with gold #ffc94d as the complementary accent; states: violet idle, gold listening, magenta thinking, lavender speaking. Saved amber defaults migrate too |
| 2026-12-02 | Listening no longer turns the orb gold (too loud): violet with a few gold sparks (1 dot in 7, 1 fragment in 5, core flicker). Phone app and Stats de-slopped: no bubbles, cards, emoji, glows, brackets or // labels; plain text links, lowercase mono status, short copy |
| 2026-12-03 | Projector + camera plan ([[Projector and camera]]) on hold until hardware arrives. Second Nano 2GB only drives the projector and streams the camera; all vision (calibration, OCR, MediaPipe hands) runs on the PC |
| 2026-12-03 | Claude Code jobs: an unknown project name makes a new app folder (Documents/Jarvis apps) instead of asking "which project?"; questions about an app's progress run `claude_code_status` in code (no invented progress); a 429 after part of a reply was spoken hands the rest to the next model; the hub ignores text matching what the PC just said ([[audio-echo]]) |
| 2026-12-03 | Threads turn on GitHub auto-merge (squash) right after opening a PR and stop, instead of waiting ~10 min for CI; fallback is a background shell wait, never model polling |
| 2026-12-03 | Hub: PC-sent keys beat keys.env (keys.env only fills gaps). Activity report says a broken source once. "Wake up, daddy's home" (dad's/daddy is home) runs the home routine with no wake word |
| 2026-12-03 | Tests use a temp memory folder (conftest). requirements.txt gets next-major caps (not exact pins: no forced upgrades, no breaking majors); yt-dlp on the hub stays unpinned on purpose. Silent `except: pass` on saves, key fetches and background jobs now print `[tag] ... (Error: msg)`; best-effort UI/cleanup ones stay silent |
| 2026-12-03 | [[Issues and fix plan]] proposed (not yet approved): reliability before new features, feature freeze until hub/PC mic checks, recorded-audio tests and a <1.5 s wake-to-audio target land |
| 2026-12-03 | ziad approved [[Issues and fix plan]] with its Critique: feature freeze on new skills (until P1 done), Gemini/Jules PRs need Claude's review before merge, auto-rollback updater (never `apt upgrade`), phrase tests, per-stage latency logs, hub/PC silent-mic checks, recorded-audio tests kept out of the public repo. D4 skipped: keep both names and the bare wake words |
| 2026-12-03 | Updates: hub's nightly update waits until a release is a day old (PC goes first); hub rolls back on 3 restarts in 10 min; systemd + Tegra watchdogs replace the Pi 3 watchdog; memory zipped before each update; never `apt upgrade` the Nano. Error-count gating of the soak was left out (soak + PC rollback cover it) |
| 2026-12-03 | Paid-call ask: still always asked (cost rule), but once per job, "yes for the next hour" allowed, and an unanswered ask expires after 60 s (skipped, phone told). Weekly self-suggest = fixes only during the freeze |
| 2026-12-03 | One persona for PC and hub in `persona/*.txt` (hub now uses the PC's fuller persona text + the reminder line; "lives in his PC and the speaker in his room") |
| 2026-12-04 | Nano Wi-Fi driver: hold the L4T kernel packages + boot-time rebuild check of `8851bu` from `~/rtl8851bu` (chosen over DKMS: simpler on JetPack 4, same result) |
| 2026-12-04 | Pi-hole on spare Pi 3 (10.0.0.173). Rogers gateway locks DNS/DHCP, so DNS is set per device (PC, iPhone, Nano) with 1.1.1.1 backup. Unbound upstream, hub `PiholeWatcher` pings Telegram when it dies |
| 2026-12-05 | Hub alerts: OLED shows an alert screen only when the mic is off or something errored (errors last 10 min); same alerts as a banner in the phone app. Gemini was asked first, but Claude's permission check on the PC blocked sending files to it, so Claude wrote it |
| 2026-12-05 | Desk sensor (LD2410C) on Nano UART pins 8/10. Fail safe: no sensor = no change. Auto light only undoes its own "off", never at 23-7, hands off 30 min after his light commands / 4 h after night routines. Reminders (not timers) wait for him. Wake word only skipped on quiet audio in an empty room |
| 2026-12-05 | Hub robotic voice fix: one Fish retry, short-reply cache in the Hikari voice, Piper (en_GB-alan) as backup before espeak-ng; a single Fish blip no longer means 5 min of espeak |
| 2026-12-05 | Desk sensor split into zones (ziad): room 3 m = lights + short welcome + reminders; desk 40 cm = OLED, desk time, debrief on sitting down. Welcome quiet 23-7 by default (asked ziad) |
| 2026-12-05 | Auto light on only after sunset / before sunrise (computed locally for Courtice), plus the 23-7 quiet rule; auto off any time |
| 2026-12-05 | Quiet hours for auto light-on and welcome: midnight to 7 AM (was 11 PM) |
| 2026-12-05 | Hub code must run on Python 3.8: no 3.9+ kwargs (IMAP4_SSL timeout=); CI runs a real Gmail IMAP connect on 3.8. Short-word Whisper checks capped at 8/min |
| 2026-12-05 | Govee: a cloud timeout/error is not a failure until the light's state says so; `control` checks `/device/state` before replying "didn't answer" (ziad saw the light turn off after being told it didn't answer) |
| 2026-12-07 | One answer per wake: when PC Hikari hears its wake word it claims it (`/pc-alive {"woke": true}`); the hub waits up to 1.2 s for a claim while the PC is on and stays quiet if claimed (8 s window), and ends its own conversation if the PC wakes mid-way |
| 2026-12-07 | Hub mic never lags more than 2 s: older audio is dropped, and audio heard while thinking/speaking is flushed |
| 2026-12-07 | Home/away from the iPhone (BLE RSSI impossible on iPhone): arrive/leave Shortcuts POST `/presence` are the main signal, home Wi-Fi ping/ARP the backup (sighting = home; silence = away only without Shortcuts). Unknown = home. While out the hub answers only "I'm home" in the room; reminders go to Telegram. `HUB_PHONE_GATE=0` turns it off |
| 2026-12-07 | Hub speed: skip the 1.2 s PC-claim wait when the desk sensor says he's in bed/across the room or away; Groq Whisper 429 backs off to local Whisper; yes/no judge capped at 2.5 s |
| 2026-12-07 | After sleeping (good night said, or desk left before 4 AM), his first return 5 AM-1 PM gets a short good-morning briefing, not "Welcome back" + debrief (ziad) |
| 2026-12-07 | Emails are read ranked (`mail_rank.py`, no model call): detail only on important ones, one line for routine, promos just counted, then offer more (ziad: too long, not deep enough on important ones) |
| 2026-12-07 | Speech-to-text: Groq free `whisper-large-v3` first on PC too (was local `small`; large is far more accurate and usually quicker), local Whisper only offline/over quota (`STT_ENGINE=local` keeps audio on the PC). Hub moved turbo -> large-v3 (same free quota). Arabic re-heard by Cohere's free Arabic model when `COHERE_API_KEY` set (~30% fewer Arabic errors than Whisper; trial key ~1000/month) |
| 2026-12-08 | Phone app redesign (ziad): less purple (neutral grey + soft lavender), smaller scale, talk/history/stats switch, Stats tabs with interactive charts, richer desk time, hub chat history (`chat.jsonl`) with search and .txt download |
| 2026-12-08 | Hub acts fully on its own (ziad: "all by himself"): unsubscribes promo senders he never opens (one-click/mailto only, never banks/school/receipts/accounts, max 3/day) and adds gym/runs + dated email items to iCloud labeled "Hikari:", no yes needed; logged + Telegram, "undo that" removes. Free models only. [[hub-autonomy]] |
| 2026-12-08 | Hub Claude without the PC: Claude Code CLI needs Ubuntu 20.04+/4 GB, the Nano has 18.04/2 GB, so it runs in an Ubuntu 22.04 Docker container on his subscription (`claude setup-token`); API key is the fallback. Only on "think hard/ask Claude", 60 calls/month cap (ziad) |
| 2026-12-08 | Proactive Hikari (ziad asked for many new proactive features, which lifts the Dec 3 feature freeze for these): all nudges go through one `Nudger` (once/day per key, 3 spoken/hour, quiet 23-8, mutable), every self-started action logged with its reason (`why.jsonl`); free services only (Open-Meteo, OSM Nominatim/OSRM), no model calls |
| 2026-12-08 | Learned routines are only offered, never automated silently: asked once ("want me to do it automatically?"), no = never asked again. Only lights and named routines are learned (safe, undoable) |
| 2026-12-08 | Knowing he's addressed (ziad: 'doing his own thing'): PC name wake needs two Whisper readings to agree (with and without the name hint; the hint made ~15 false 'Nour.'/'Hikari.' wakes a day) plus no_speech_prob < 0.6; after a bare-name wake the first sentence is judged (PC: model may [ignore]; hub: free Groq yes/no) and a silent false wake says nothing; PC follow-up window 12 -> 10 s. Hub mute: GPIO button + 'mute'/'stop listening' + phone/Telegram 'unmute' |
| 2026-12-08 | Council of AIs (ziad): independent answers + anonymous peer ranking (own answer left out, shuffled) + chairman, no multi-round debate (research: debate adds little over voting and can flip right answers). Strong free models only, one per provider; Self-MoA fills to 3 seats. Claude chairs only when he says 'with Claude' (hub: counts toward 60/month). Triggered only by asking for the council |
| 2026-12-08 | Council decides on its own (ziad): only safe, logged calls on the hub (veto an unsubscribe or calendar add by majority; borderline unsubscribes need everyone). Default = the old rule when no council. Hikari offers the council on real decisions. Added free providers NVIDIA, Z.ai GLM, Cohere (chat); council seats 4 -> 5 |
| 2026-12-08 | Self-upgrade (ziad): "upgrade yourself" or doing badly (signals from requests + logs) -> council (free) picks max 2 -> Claude Code (`claude -p`, his plan) on its own branch/worktree -> gate outside the agent (protected files incl. keys/config/safety/updater/council/its own code, secrets, no removed/skipped tests, 800 lines, no new test failures vs main) -> PR auto-merges on CI. Auto trigger runs silently then reports (ziad chose this over asking; overrides the ask-before-paid rule for this only), max once a day, 3 runs a day. PC off 3 h after he asked at the hub -> hub does it (Docker Claude Code, HUB_GITHUB_TOKEN, CI is the test gate, counts toward 60/month). "Undo the last upgrade" closes or reverts |
| 2026-12-08 | Feature freeze (Dec 3) lifted by ziad: `SELF_SUGGEST_FIXES_ONLY` removed; self-suggest proposes features again |
| 2026-12-08 | Hub key sync on update (ziad): every hub start (update, install_nano.sh, reboot) forces a /keys fetch at first PC contact, then 6 h. Hub drops ANTHROPIC_API_KEY even if sent; logs key names only. ICLOUD_CALENDAR added to FREE_KEYS; test keeps every *_API_KEY/_TOKEN in .env.example (but Claude/Fish) in FREE_KEYS |
| 2026-12-09 | More control (ziad, "give him more power"): permission tiers for every tool. Safe = arrange/read/switch; ask first = anything that loses work, cuts him off, sends, deletes or installs (CONFIRM, then his own yes next turn; jobs/emails can't approve); never = keys, config, safety rules, Hikari's own folder. "Don't ask" per tool only via memory/permissions.json by hand. Not done: Canvas submitting, reading his Telegram chats (bot API can't), smart-home beyond Govee (no other devices known), phone actions beyond notes (iOS needs Shortcuts on his side) |
| 2026-12-09 | More autonomy (ziad: "all"): hub/agency.py. Auto-send only routine replies (thanks / got it / yes to a free time) to people he has emailed, council unanimous, 15-min cancel window, signed "Sent by Hikari"; else Gmail Drafts. Follow-ups drafted, sent on his word. Voice chores. Hard limits never lifted: money, deleting, secrets/config. Levels 2/1/0 by voice; level 0 pauses autonomy.py too |
| 2026-12-09 | Second Nano (ziad: 'double the power'): NOT pooled into one model (2 GB each, llama.cpp RPC over the network is slower than one board for small models; big models don't fit even split). It's a helper: local brain (Gemma 3 1B, llama.cpp CPU in Docker) when offline/all free brains fail, Whisper base.en STT, Telegram standby if the main hub dies. Linked by Ethernet cable with NetworkManager 'shared' on the main hub (no 2nd Wi-Fi adapter). First hub to pair keeps it |
| 2026-12-09 | Faster free brains: hub asks a 2nd provider if the 1st hasn't answered in 2.5 s (hedged, max 2 in flight). Added SambaNova (gpt-oss-120b) and Cloudflare Workers AI (@cf/openai/gpt-oss-120b) on PC, hub and council |
| 2026-12-09 | Hikari's mind (ziad: brain-like memory, background tasks, local model checking everything): [[mind]]. Store = plain Obsidian markdown notes (own vault `memory/mind`, not the dev vault), word + link search, optional PC embeddings, no vector DB (Nano 2GB). Background thinker on the helper Nano's local model (free cloud fallback, never Claude); jobs run only on the hub when paired; agency HARD_NO tasks never run; problems said once, quiet-hour messages retried; one stale idea a day. Sync newest-wins |
| 2026-12-09 | Timers say their exact end time when set (PC skill and hub fixed command) and in the timer list (ziad asked) |
| 2026-12-09 | Tests may only start allowlisted programs (python, git, gh, taskkill, ...); everything else, key presses, mouse/window moves and shell opens are no-ops (the self-upgrade gate runs the suite on his PC). Phone Wi-Fi presence: UDP 5353 nudge + only REACHABLE counts; MAC beats a stale PHONE_IP |
| 2026-12-10 | Groq Whisper free limit (ziad: "he can't hear me"): 429 rest doubles on each 429 in a row (max 1 h); hub name-spots never spend a Groq call while resting and are capped 6/min + 60/h; a turn nobody could transcribe says the real reason (limit + back-at time, Telegram meanwhile) once per 30 min instead of "mic muted"; PC skips the cloud for near-silent audio |
| 2026-12-10 | PC mic counts as silent when its loudest sample is <= `mic_health.NEAR_SILENT` (8), not only pure zeros: after the Dec 9 driver crash it sent +-1 dither and passed every check |
