---
type: plan
tags: [plan, hub, brain]
summary: "Plan (Dec 2): real conversations on the hub, talking-to-me check, personality, memory, stats dashboard, OLED, phone app"
updated: 2026-12-02
---
# Smarter Hikari

Asked by ziad on 2026-12-02. Planning only; nothing built yet. Order is a recommendation, ziad picks.

## 1. Real conversations on the hub (built Dec 2, with layers A+B of 2)
Now: [[hub-nano_hub]] `_converse` answers one request and keeps listening only if the reply ends in "?".
- Keep listening ~8 s after every reply (follow-up window), reset on each turn; end on silence or "that's all".
- Every follow-up goes through check 2 first, so room chatter doesn't trigger him.
- Keep a short rolling history (already 6 turns in `Brain.think`); raise to ~10 and drop it after 5 min quiet.
- OLED shows "still listening" with a countdown bar during the window.

## 2. Is he talking to me?
Nano is 2 GB shared RAM, so a 3B model won't fit next to Whisper/TTS.
- Layer A (free, no model): his name, inside the follow-up window, reply continuity (answers a question Hikari asked), no second voice, loudness. Most cases end here.
- Layer B (recommended): only when A is unsure, ask Groq `llama-3.1-8b-instant` "is this addressed to the assistant? yes/no" (~50 tokens, free tier, ~0.2 s).
- Layer C (offline/experiment): Qwen2.5-0.5B Q4 via llama.cpp on the Nano (~400 MB). Test speed before committing.
- Later: voice ID (speaker embedding) so other people's voices never count.

## 3. Personality that pushes back (built Dec 2)
Prompt-only, cheap. One shared persona file used by PC and hub: dry British butler, opinions allowed; if a request has a clearly better option, say it in one line, then do what ziad decides (no nagging, once per request). Occasional proactive tips tied to memory (e.g. calendar clash, weather before plans).

Dec 2 later: human-like persona added on top (config.PERSONA, hub PERSONA, llm._canned drops stock closers, varied fillers). Sources: LiveKit voice-prompting guide, langgptai/awesome-voice-prompts, Mike-stone12/ai-companion PR #110, protoVoice fillers.

## 4. Cross-referencing info about ziad (built Dec 2: PC already matched facts; hub now gets them)
PC has [[brain-memory]] facts + [[brain-auto_memory]]; the hub has none.
- Sync PC facts to the hub on pairing / nightly.
- Before each answer, pick the few facts that match the request (keyword match, `memory.terms`) and add them to the prompt; never the whole file.
- Optional "about ziad" profile note he can edit.

## 5. Stats dashboard (built Dec 2: /stats.html; shows Claude tokens, not $ cost yet)
[[brain-usage]] already keeps daily token totals (`memory/token_use.json`).
- Log one line per request (JSONL): time, device (PC/hub/phone), model, tokens in/out, est. cost, latency, skill, short question.
- Page "Stats" in the phone web app ([[hub-phone_api]] `/stats`): tokens and cost per day, model mix, uses per device/hour, top questions (FAQ = most repeated normalized questions), slowest answers, failures.
- PC sends its log to the hub; one dashboard for everything.

## 6. Nicer OLED (128x64 mono) (built Dec 2: eyes, clock, song scroll)
[[hub-oled]]. Animated face/eyes per state (idle blink, listening, thinking, speaking), big clock + weather icon when idle, song title scroll + progress bar, follow-up countdown. Built: per-state eyes, clock/date, song scroll ([[hub-oled]]). Not yet: weather icon, progress bar, follow-up countdown.

## 7. Phone app update
[[Phone app]]: chat history, Stats tab (5), PNG touch icon, Approve/Deny. Waiting on ziad for what he wants changed.

## Who builds what
Claude: 1, 2, 3+4 (prompt and design). Gemini: 6, stats page UI, tests. See [[Claude and Gemini]].
