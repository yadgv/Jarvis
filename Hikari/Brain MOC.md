---
type: moc
tags: [moc, brain]
summary: "How Hikari thinks: model choice, memory, safety, settings."
updated: 2026-12-15
---
# Brain MOC

How Hikari thinks: model choice, memory, safety, settings.

- [[brain-auto_memory]]: Remember things without being asked: after each conversation turn, a quick background call picks out lasting facts about him ('his sister is Mona', 'h
- [[brain-backup]]: Backup brain: a free model on OpenRouter, used when Claude can't answer (credits ran out, key problem, rate limit)
- [[brain-cache]]: Answers Hikari has already worked out, reused instead of asking a model again
- [[brain-language]]: Two languages, two names: Hikari speaks English, Nour speaks Arabic
- [[brain-situation]]: 'Right now' line in the prompt: next event, weather, timers
- [[brain-fresh]]: Live-fact questions get a web search first
- [[brain-planner]]: Several jobs in one request: all of them get done
- [[brain-lessons]]: Learns from his corrections ('no, I said Tuesday') and follows the lesson later
- [[brain-open_loops]]: 'I need to X tomorrow' -> reminder set without asking
- [[brain-llm]]: The brain: Claude, conversation memory, and tools (see skills/)
- [[brain-local_llm]]: Optional: answer easy questions with a free model running on this PC (Ollama)
- [[brain-memory]]: Memory that survives restarts
- [[brain-network]]: Is the internet up? Answers in well under a second and remembers the answer for a few seconds, so Hikari never sits through a 10 second timeout to fin
- [[brain-offline]]: The basics with no internet
- [[brain-paid]]: Ask before using the paid AI (Claude)
- [[brain-permissions]]: Permission tiers for tools: safe / ask first / never (keys, config, safety, own code)
- [[brain-providers]]: Which brain answers, cheapest first (config.BRAIN_ORDER)
- [[brain-safety]]: Safety checks borrowed from OpenJarvis (github.com/open-jarvis/OpenJarvis, Apache License 2.0, Copyright the OpenJarvis authors):
- [[brain-settings]]: Settings he can change by voice ('talk faster', 'be more casual', 'call me Ziad') or in the orb's right-click Settings window
- [[brain-textfix]]: Clean up text before it's drawn or spoken
- [[brain-usage]]: Counts the tokens Hikari sends to the AI models, so savings can be measured
- [[mind]]: Hikari's mind: linked notes, background thinking/watching, idle thinker, PC<->hub sync ([[Hikari's mind]])
- [[council]]: Council of AIs: several free models answer, rank each other blind, a chair decides
- [[brain-vision]]: Free picture understanding: Gemini (or GitHub Models) looks at a screenshot before Claude is ever asked
