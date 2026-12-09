---
type: log
tags: [history]
summary: "Every merged change by date, newest first (from git log)"
updated: 2026-12-09
---
# Change history

Generated from `git log`. Refresh by re-running the export.


## 2026-12-09
- Timers say their exact end time when set and when listed (PC and hub).

## 2026-12-08
- Self-upgrade: "upgrade yourself" / doing badly -> council picks -> Claude Code gated PRs, hub fallback, undo; feature freeze lifted.

## 2026-12-01
- Add Nightcore and Nasheed YouTube playlists (#173)
- Play whole playlists by voice (PC: any Library playlist, YouTube playlist fallback; hub: YouTube playlists with skip/previous/shuffle) (#172)
- Room hub: restart itself when the microphone stays dead (sound not ready at boot) (#171)
- Room hub: several commands at once, better at hearing his name, OLED screen (#170)

## 2026-11-30
- Room hub answers Telegram while the PC is off (#169)
- Room hub: faster replies (streamed voice, PC status checked in the background, shorter end-of-speech wait, timings in the log) (#168)
- Room hub: routines (good morning, set the mood, going to sleep, focus, party, movie, leaving, home) (#167)
- Room hub: wait for PulseAudio at boot so it speaks after a power cut (#166)
- Room hub: play music; shut off music closes Chromium (#165)
- Room hub: 'Hikari, <request>' in one breath, name again re-greets; lights to max/min (#164)
- Room hub: only answer when spoken to (one request per 'Hikari', more only after a question; ignore noise and its own voice) (#163)
- Room hub: more ways to hear Hikari/Nour, short follow-ups, prayer times, all iCloud calendars, 'can you' light commands (#162)
- Lights: 'turn it back on' / 'down to 50%' run directly; quiet extension disconnects (#161)
- Room hub: use the calendar links from config.py when keys.env has none (#160)
- Room hub: wake on Hikari / Nour said on its own; read a Windows .env copy (#159)
- Room hub: calendar and Gmail while the PC is off; share those settings from the PC (#158)
- Wake on Hikari and Nour again (#157)
- Understand Arabic speech: Groq large Whisper for Arabic (#156)
- Releases on every merge, auto-update and rollback for PC and Nano (#155)
- CI: lint, Windows tests, test bench, hub checks (#153)
- Answer from his own files (RAG): index School + memory, cite sources (#154)
- Fix failed voice training; skip broken wake word models (#152)
- Rename Jarvis to Hikari (#151)
- Quran: read, search and Alafasy recitation (#150)
- Arabic greetings, الله يوفقك after study, spoken translator (#149)
- Arabic mode: Nour (Arabic) and Hikari (English) with auto language switch (#148)
- Keep tool requests away from the local model; fix 'open YouTube and play' (#147)
- Fix game-mode startup crash, pointer menu search, 3D save fallback (#146)
- Add COMMANDS.md: demo-worthy voice commands, linked from README (#145)
- Bug check: wake reply heard as speech, game-mode 'yes' too eager, timer adds taken as goals, held lines freezing the orb (#144)
- Game mode: ask first instead of switching on by itself (#143)
- Fix game mode hiding Jarvis and blocking hotkeys (#142)
- Answer the wake word with a spoken 'Yes, sir?' instead of the beep (#141)
- Add focus mode and game mode (#138)
- Track habits and goals by voice: check-ins, streaks, evening check-in, weekly recap (works offline) (#139)
- Add voice macros: 'when I say X, do Y', saved and run with no model (#137)
- Lecture and meeting notes: live transcript, then summary and to-dos in School (#140)
- Add weekly prayer-time fetch and reminders before each prayer (#135)
- Add explain_screen tutor mode: free screen text first, free vision next, Claude last (asks first) (#136)
- Govee: find the light on Windows, offer light tool to the model (#134)
- Govee light control (LAN first, cloud fallback), no model needed, on PC and room hub (#133)
- Room hub: go through PulseAudio when it holds the EMEET; quieter mic retries (#132)
- Room hub: hear with internet before pairing, install local Whisper reliably, wget install (#131)

## 2026-11-29
- Room hub for the Jetson Nano: wake word on the Nano, PC answers when on, free brains when off (#130)
- Playlist pick and media keys after a question or room chatter; "stop talking" no longer shuts down (#129)

## 2026-11-27
- Ask about his saved playlists before playing music (#128)
- Pointer: find uiautomation's _AutomationClient in its inner module (#127)
- Add .env.example listing every setting Jarvis reads from .env (#126)
- Pointer guide: skip Jarvis's own text, find open menus, handle "type" steps (#125)
- Pointer walkthroughs: 'show me how to...' guides him on screen and moves on when he clicks (#124)
- Save tokens: simple commands with no model, saved answers and drawings, fewer tools for Claude, token count (#123)
- Lecture on screen, Canvas sign-in on 'yes', no 'done' before a background job is (#122)
- Shortcuts: ignore Ctrl+Alt+H/J when the keys aren't really held (#121)
- send_to_phone: links, decks, briefs, files and notes to his Telegram (#120)
- Catch spoken promises with no tool; Gemini quota 429 isn't a billing error (#119)
- Talk tests survive running out of free models; GitHub 'OK' retried unstreamed; quiz fixes (#118)

## 2026-11-26
- Pointer: outlined arrow in Jarvis's colour; point requests routed directly; log fixes (#117)
- Pointer: smaller arrow, glide trail, draw-on ring with corner brackets, sliding label, soft fades (#116)
- Pointer: 'show me your pointer' test, [pointer] log lines, Design tab no longer restyles (#115)
- Jarvis's own pointer: point_at and step-by-step 'show me how' guides (#114)
- Restyle the deck he has open, presenter scripts, unread email routing, varied slide layouts (#113)
- Log check fixes: one 3D job per request, part named in 'name', Apple Music retry (#112)
- Keyboard shortcuts: Ctrl+Alt+J types to Jarvis, Ctrl+Alt+H shows/hides the text (#111)
- Empty 'OK' replies: name the model, rest it longer each time; report says which models failed (#110)
- Jarvis talks to Jarvis: talk_tests.py with a simulated user and a judge (#109)
- Fixes from the first live test run: Gemini tool calls, failures after a tool, bracket notes (#108)
- Conversation test bench: run_tests.py asks Jarvis real questions with dry-run tools (#107)
- Fix free-model replies, Mistral 402, YouTube playback and 3D fix retries (#106)
- Split screen, designed slides with restyle, real .docx, clearer goodbyes (#105)
- Add Cerebras, Gemini, Mistral and GitHub Models as free fallbacks; free vision (#104)
- Use the screen for "this article" in every tool; Brave; fewer tokens (#103)
- Make "brief this article" work without the model choosing it (#102)
- Add "test my phone alerts" command (#101)
- Fix screen reading, orb box and self-hearing; phone approvals (#100)
- Let Jarvis read the screen as text, free and without screenshots (#99)
- Brief an article in a split screen; wide, see-through Jarvis windows (#98)
- Jarvis's own 3D viewer for designed parts (#97)
- Saying "Jarvis" mid-conversation continues it; fewer mishearings (#96)
- Fix late job reports, scrap replies, junk memories, autostart re-saving (#95)
- Orb: own window so the text panel stays put; slips off screen when idle (#94)
- Whiteboard: clean board for each new topic, ask when unclear, see-through window (#93)
- Whiteboard: holographic HUD look (#92)
- Orb glides around the screen while active, then back to its corner (#91)
- Smoother conversations: keep listening until he's quiet or says he's done (#90)
- "What did I do today?": a recap of the day from jarvis.log (#89)
- Canvas: class files, study notes and what's due, via a one-time browser sign-in (#88)
- Exact calculator with units and conversions (#87)
- Reminders for when he's back at the PC (#86)
- Smart clipboard: explain, summarize, translate, fix or solve what he copied (#85)
- Study mode: quizzes from his notes, Pomodoro sessions and focus nudges (#84)
- Ask before using Claude, and run long jobs in the background (#83)
- Smoother animations: orb, text panel, task chip, click ripples, whiteboard camera (#82)
- Settings window on the orb's right-click menu, and the whiteboard opens on top (#81)

## 2026-11-25
- Fast startup: Whisper and the extras load in the background, every step timed in the log (#80)
- Reliable free models: retired model gone, lean prompts, no code or self-talk aloud, no false claims (#79)
- Fixes from the first Windows run: OpenSCAD errors, ignored answers, speech timing log (#78)
- Claude Code builds small apps and web pages by voice, then opens them (#77)
- 3D printable parts: OpenSCAD files by voice, STL and preview if OpenSCAD is installed (#76)
- Whiteboard: function plots, free-body diagrams and circuit schematics (#75)
- Whiteboard: mind maps and timelines (#74)
- Documents and charts: Word, slides, Excel with charts and PDF by voice (#73)
- Files: show the sort plan as a before-and-after tree on the whiteboard (#72)
- Files: make, find, read and tidy his files, with a yes before bulk changes (#71)
- Whiteboard: always Jarvis's own board, and it reopens (#70)
- Whiteboard: clear and reopen reliably; no more garbled symbols (#69)
- Whiteboard: clear/close by voice, and draw smoothly (#68)
- Offline: answer internet questions at once instead of lagging (#67)
- Whiteboard: draw from accurate templates instead of model-made SVG (#66)
- Whiteboard: draws diagrams and explains them step by step (#65)
- Open Jarvis like an app: Desktop and Start menu shortcut with the orb icon (#64)
- Delete calendar events, open YouTube as a site, repeat volume, faster Apple Music (#63)
- Fix Telegram voice notes and bare "Jarvis" in follow-ups (#62)
- Pick the offline voice with one setting, hear samples, use the full Kokoro model (#61)
- Telegram bot pauses quietly while offline and resumes on its own (#60)
- Basics work without wifi: offline commands, local model, quick offline detection (#59)
- Claude as the last resort: Groq's free models answer first (#58)
- Let background jobs suggest actions that wait for a spoken yes (#57)
- Optional local Ollama model for easy questions (#56)
- Use Kokoro as the local backup voice before Piper (#55)
- Remember facts automatically after each chat (#54)
- Safety: prompt-injection warnings on outside content, and a loop guard (#53)
- Screen tasks: stop failing with "Invalid signature in thinking block" (#52)
- Wake on just "Jarvis", not only "Hey Jarvis" (#51)
- Read every iCloud calendar (one per class), add to a named one (#50)
- Fix Telegram poll crash, 1-second recordings, and calendar choice (#49)
- Third person in the room (opt-in) (#48)
- Spoken progress during long tools (#47)
- Standing jobs and watches (#46)
- Hold-a-key dictation and edit selected text by voice (#45)
- Claude Code by voice: plan, confirm, run in the background, report back (#44)
- Plug in any MCP server as Jarvis tools (#43)
- What's the buzz: last 30 days of Reddit, Hacker News, Polymarket and news (#41)
- Cheaper PC control: direct actions and app buttons before screenshots (#42)
- Borrow 7 ideas from other open-source assistants (#40)
- Talk to Jarvis from your phone over Telegram (#39)
- Arduino over USB: switch pins and read sensors by voice (#38)
- Change Jarvis's personality and voice by voice (#37)
- Reply to Gmail by voice, sent only after a spoken yes (#36)
- Screen control step 3: longer tasks across apps (#35)
- Read and summarise new Gmail (read-only) (#34)
- Play songs, artists and playlists in Apple Music by voice (#33)
- Morning briefing on the first hello of the day (#32)
- Widget: see-through text panel; orb no longer moves when it opens (#31)
- New skills: news headlines and saved reminders (#30)
- Add events to the iCloud calendar (CalDAV) (#29)
- Start with Windows: login autostart for the widget, easy to turn off (#28)
- Follow-ups: ignore room chatter after a reply (#27)
- Stop Jarvis freezing and slowing down on long sessions (#26)
- Speak sooner: stream Fish Audio and show text as the voice starts (#25)
- Orb: remove the black disc so the dots float on the desktop (#24)
- Backup brain: free OpenRouter model when Claude credits run out (#23)
- Use the computer: clicks and typing via the computer use toolset (#22)
- Fix silent replies, thinking-signature error and false self-corrections (#21)
- Look at the screen: screenshot + vision model on request (#20)
- Widget: really hide the text box until you click to type (#19)
- Widget: top-right corner, text box on click, more solid orb backing (#18)
- Turn the window into a small corner widget (#17)
- Stop recording when you stop talking, even with background voices (#16)
- Particle-orb window, clearer GUI startup, Apple Music app (#15)
- Merge pull request #14 from yadgv/claude/gui
- Add a desktop window for talking to Jarvis
- Merge pull request #13 from yadgv/claude/icloud-calendar
- Use the iCloud calendar by default and accept webcal:// links
- Merge pull request #12 from yadgv/claude/barge-in
- Merge pull request #11 from yadgv/claude/calendar
- Interrupt Jarvis by saying "Hey Jarvis" while he talks
- Mention the calendar in the system prompt
- Merge main into calendar
- Merge pull request #10 from yadgv/claude/pc-control
- Read the calendar by voice (private iCal link)
- Control the PC by voice: apps, volume, media, lock
- Merge pull request #9 from yadgv/claude/setup-tests-pi
- Block real network in tests
- Setup and robustness: tests with CI, log file, Raspberry Pi install
- Merge pull request #8 from yadgv/claude/search-shutdown-speed
- Fix web search and voice shutdown, add share prices, faster replies
- Merge pull request #7 from yadgv/claude/home-city
- Set home city to Courtice, Ontario
- Merge pull request #6 from yadgv/claude/tools-timers-weather-search
- Keep weather f-string compatible with Python before 3.12
- Add tools: timers and alarms, weather, web search
- Merge pull request #5 from yadgv/claude/persistent-memory
- Memory that survives restarts
- Merge pull request #4 from yadgv/claude/current-time
- Tell Jarvis the current local date and time
- Merge pull request #3 from yadgv/claude/setup-hints
- Show how to install the voice detector and load API keys from .env
- Merge pull request #2 from yadgv/claude/speech-detection-streaming
- Detect speech with a voice detector and stream spoken replies
- Merge pull request #1 from yadgv/claude/project-thread-wqt5u2
- Keep Fish Audio key default in config.py
- Add Jarvis Phase 1 with wake word and listening fixes
- Initial commit
