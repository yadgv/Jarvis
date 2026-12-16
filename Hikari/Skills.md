---
type: moc
tags: [moc, skills]
summary: "Every skill in skills/, grouped, one line each"
updated: 2026-12-16
---
# Skills

Tools the model can call. Registered in [[skills-registry]] (`skills/__init__.py`). Plain commands skip the model via [[brain-offline]].

## Study & school
- [[skills-canvas]]: Canvas (the school's course site): class files into his folders, study notes on them, and what's due
- [[skills-study]]: Study mode: quizzes from his own notes, Pomodoro sessions and focus nudges (focus minutes logged)
- [[skills-school]]: 'When's my next exam?', 'how much did I study this week?', evening 'due tomorrow' heads-up
- [[skills-lecture_notes]]: Lecture and meeting notes: Hikari listens to a class or a call, then writes a summary and the to-dos into Documents/School
- [[skills-my_files]]: Answers from his own files (RAG): class files, lecture notes and Hikari's memory
- [[skills-documents]]: Real documents from a sentence: Word, PowerPoint, Excel (with a chart) and PDF
- [[skills-whiteboard]]: The whiteboard: Hikari draws a diagram and talks you through it step by step
- [[skills-diagram]]: Turns a structured description of a diagram into a clean, readable SVG
- [[skills-visuals]]: More whiteboard drawings: mind maps and timelines
- [[skills-hud]]: The whiteboard's holographic look: recolours the diagrams (drawn in light 'paper' colours by diagram.py and visuals.py) for a dark glass HUD, so the d
- [[skills-workspace]]: Doc workspace: Hikari briefs an article or PDF, and you both edit the brief
- [[skills-vocab]]: Teach Hikari's hearing a word: 'Hikari, learn the word breadboard'

## Screen & PC control
- [[skills-sight]]: Seeing the screen as text, for free: 'what's on my screen?', 'read me that error', 'what does this page say?', 'show me this page's code'
- [[skills-screen]]: Look at the screen: 'what's on my screen?', 'read me that error', 'which tab is open?'
- [[skills-pointer]]: Hikari's own pointer, for showing him things on screen: 'where's the export button?', 'show me how to add a slide number in PowerPoint'
- [[skills-computer]]: Use the computer: 'open YouTube and search for lo-fi music', 'turn on dark mode', 'find the email from Sam and open it'
- [[skills-ui_automation]]: Tier 2 of PC control: read an app's buttons and boxes as text and use them by name, through Windows UI Automation (the accessibility API screen reader
- [[skills-quick_actions]]: Tier 1 of PC control: do it directly, with no screenshots and no big model
- [[skills-pc_control]]: Control the computer by voice: open apps, volume, media keys, lock screen
- [[skills-windows_control]]: Windows, running apps, power, Wi-Fi/Bluetooth, Recycle Bin, screenshots, winget installs, PC status; risky ones ask first ([[brain-permissions]])
- [[skills-browser_bridge]]: The browser tells Hikari what's on the page: no screenshots, no clicking
- [[skills-screen_time]]: Screen time per app/site ('how long was I on YouTube today?'), daily limits as a heads-up, reminders when an app opens
- [[skills-layouts]]: Window layouts: 'save this layout as study', 'restore my study layout', 'restore my last session', 'where was I?'
- [[skills-projector_apps]]: Projector desk apps by voice: 'put a timer / the arc reactor / a ruler on the desk', 'save this desk as study' ([[Projector desk apps]])
- [[skills-hudwin]]: Where Hikari's own windows (whiteboard, 3D viewer, doc workspace) go
- [[skills-clipboard_tools]]: Smart clipboard: do something with whatever he just copied; clipboard history ('copy the link I copied earlier')
- [[skills-text_tools]]: Copy the selected text and paste text into whatever app has focus
- [[skills-edit_text]]: Edit by voice: select text in any app and say 'make this more formal', 'fix the spelling', 'translate this to French'

## Home & life
- [[skills-govee]]: Govee Wi-Fi light (H6004 bulb): on/off, brightness and colour
- [[skills-music]]: Play a song, artist, album or playlist by name in the Apple Music app
- [[skills-prayer]]: Prayer time reminders
- [[skills-quran]]: Quran: read, search and listen (recited by Mishary Alafasy)
- [[skills-reminders]]: Reminders for any day and time
- [[skills-timers]]: Timers and alarms (says the timer's exact end time)
- [[skills-projector_wall]]: Projector wall: 'play Minecraft music' (music + Minecraft scene), 14 scenes, 'change the scene', 'dim the wall', 'make it snow' ([[projector-wall]])
- [[skills-camera]]: Webcam: 'what's this?', 'read this label', 'check my homework', camera on/off, room watch, wave, break nudges ([[camera]]); `camera_more` = wave 2 ('where are my keys?', scans, gestures, timelapse...; [[camera_kit]])
- [[skills-desk]]: Desk mode hands: 'calibrate the desk', nudge the cursor, tracking status ([[projector-desk]])
- [[skills-goals]]: Goals: 'my goal is to...', planned steps and check-ins every few days
- [[skills-habits]]: Habits and goals, tracked by voice
- [[skills-self_suggest]]: Weekly ideas for upgrading himself, to [[Suggestions]] and his phone
- [[skills-self_upgrade]]: "Upgrade yourself" / doing badly: the council picks upgrades, Claude Code makes gated PRs; "undo the last upgrade"
- [[skills-sticky]]: Sticky notes for when he's back: 'remind me to email the prof when I get back to my PC'
- [[skills-jobs]]: Standing jobs and watchers: 'every weekday at 8, tell me the weather and my first meeting', 'every Monday at 9, sum up my unread email', 'check every 
- [[skills-macros]]: Voice macros: 'when I say 'study time', open Canvas, Apple Music and Notes'
- [[skills-modes]]: Focus mode and game mode
- [[skills-briefing]]: Morning briefing: weather, today's calendar, reminders and a few headlines
- [[skills-weekly_review]]: Weekly review and plan: 'plan my week', 'how did my week go?'; Sunday 7 PM to his phone
- [[skills-recap]]: 'What did I do today?': a recap of the day from Hikari's own log
- [[skills-suggestions]]: Approve-later queue: background jobs can suggest an action, and it waits for his yes

## Info
- [[skills-weather]]: Weather from Open-Meteo (free, no API key)
- [[skills-news]]: News headlines from Google News (free RSS, no key)
- [[skills-web_search]]: Web search through DuckDuckGo (free, no API key)
- [[skills-stocks]]: Share and crypto prices from Yahoo Finance's public chart endpoint (no key)
- [[skills-research]]: Deep research: parallel searches, sourced report to Documents/Research and his phone; shopping/trip research too (never buys)
- [[skills-shopping]]: Price watch: 'tell me when this drops under $200'
- [[skills-deal_finder]]: Deal finder: 'find me a deal on X' / 'find this' (camera); best Canadian links to his phone, then 'open them on the PC?' ([[deals]])
- [[skills-buzz]]: whats_the_buzz: what people have been saying about a topic over the last 30 days
- [[skills-calendar_events]]: Read your calendar from a private iCal link (read-only, no sign-in setup); `find_free_time` finds open gaps
- [[skills-icloud_calendar]]: Add, move and delete events in your iCloud calendar (CalDAV); picks sensible times + travel blocks via [[scheduling]]
- [[skills-email_reader]]: Gmail: read, reply, send new, archive/star/label/trash (IMAP/SMTP; sending and trashing ask first)

## Make & build
- [[skills-images]]: Pictures from a sentence: 'make me a picture of...' (free: Cloudflare FLUX or Pollinations)
- [[skills-cad]]: 3D printable parts: 'Hikari, make me a phone stand' writes an OpenSCAD file
- [[skills-viewer3d]]: Hikari's own 3D viewer: shows the parts he designs in a holographic window
- [[skills-mind_tools]]: His mind on the PC: save ideas/people, background think/watch tasks, search memory, status
- [[skills-council]]: Council of AIs: 'ask the council ...', free models debate anonymously, a chair decides (Claude only if he says so)
- [[skills-claude_code]]: Claude Code by voice: coding jobs, new apps, and 'think hard' (hard question on his Claude plan, asks first)
- [[skills-arduino]]: Talking to an Arduino over USB (works the same on Windows and the Pi)
- [[skills-background]]: Long jobs run in the background, so he can talk to Hikari meanwhile
- [[skills-files]]: His files: make them, find and read them, and tidy his folders

## Talking & settings
- [[skills-personality]]: Changing how Hikari talks, by voice: style, reply length, what he calls you, speaking speed and voice
- [[skills-language_tools]]: Switch between Hikari (English) and Nour (Arabic) when he asks in his own words
- [[skills-translate]]: English <-> Arabic translator, spoken aloud: 'how do you say 'good luck' in Arabic?', 'ترجم لي: where is the library'
- [[skills-memory_tools]]: remember / forget: long-term facts about the user (stored by brain.memory)
- [[skills-phone]]: Reaching him on his phone when he's away from the PC
- [[skills-system]]: Turning Hikari off by voice, and starting him with Windows
- [[skills-mcp_tools]]: Use any MCP server's tools (Model Context Protocol, modelcontextprotocol.io)

## Other
- [[skills-quick_fun]]: Coin, dice, 'pick X or Y', random number, 'how many days until Christmas' (offline, instant)
- [[skills-calculator]]: An exact calculator with units, so sums aren't left to a language model's guesswork: 'what's 3.2 kN times 45 mm', 'convert 350 kelvin to Fahrenheit', 

