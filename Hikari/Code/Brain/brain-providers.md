---
type: code
area: brain
path: brain/providers.py
summary: "Which brain answers, cheapest first (config.BRAIN_ORDER)"
aliases: [providers.py]
tags: [code, brain]
updated: 2026-12-15
---
# brain/providers.py

Which brain answers, cheapest first (config.BRAIN_ORDER).

## Docstring (more)
groq        Groq's free API (console.groq.com): fast open models with tool use.
              Each model has its own free limits, so when one is rate-limited
              the next in GROQ_MODELS takes over.
  cerebras, gemini, mistral, github, nvidia, zai, cohere (Dec 8)
              More free APIs with the same OpenAI-style format, each used only
              when its key is in .env (see FREE below).
  openrouter  OpenRouter's free models (50 requests a day).
  claude      Claude, paid: the last resort. Screen control and looking at
              the screen always use Claude.

A brain that fails before saying anything is rested for a while and the next
one answers instead, so a busy free model never leaves him without a reply.

## Public names
- `resting`
- `rest`
- `groq_available`
- `has_key`
- `free_targets`
- `groq_targets`
- `order`

## Uses
`brain`

## Lines
150

## Steady brains first (Dec 15)
`record()` (called by [[brain-llm]] `_chain`) keeps each model's and provider's last results for 30 min. `penalty()`: 1 per failure, 0.5 per slow (>8 s) answer, ignored under 2. Models within a provider and free providers among themselves are stably sorted by it; OpenRouter/Claude keep their place in BRAIN_ORDER. In memory only.

Part of [[Brain MOC]]
