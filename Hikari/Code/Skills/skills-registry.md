---
type: code
area: skills
path: skills/__init__.py
summary: "Hikari's skills (tools the language model can call)"
aliases: [__init__.py]
tags: [code, skills]
updated: 2026-12-09
---
# skills/__init__.py

Hikari's skills (tools the language model can call).

## Docstring (more)
Each skill module exposes SKILLS: a list of dicts with
    name, description, parameters (JSON Schema), run(args) -> str
That's provider-neutral: anthropic_tools() and openai_tools() turn it into the
format Claude or an OpenAI-style API (Groq, OpenAI, Ollama...) expects.

## Public names
- `new_turn`
- `register`
- `anthropic_tools`
- `openai_tools`
- `mentions_files`
- `mentions_canvas`
- `mentions_board`
- `screen_intent`
- `mentions_screen_followup`
- `restyle_intent`
- `script_intent`
- `email_intent`
- `point_target`
- `guide_intent`
- `pointer_test_intent`
- `route`
- `phone_send_intent`
- `phone_test_intent`
- `brief_intent`
- `pick_tools`
- `set_progress_handler`
- `progress`
- Fillers (`FILLERS`, `DEFAULT_FILLERS`, `STILL_WORKING`) vary at random, never the same line twice; first after `PROGRESS_AFTER` = 2.5 s
- `task_label`
- `run`

## Uses
`brain`, `brain.safety`, `skills`

## Lines
743

Part of [[Skills]]

Dec 9: `run()` calls `brain.permissions.gate()` after the loop guard; ask-tier tools get `confirmed`/`cancel` params at import. `new_turn(text)` keeps what he said (`said`) so a held CONFIRM needs his own yes. `PC_WORDS` adds the new PC/account tools to `pick_tools`, plus any tool with a held question.
