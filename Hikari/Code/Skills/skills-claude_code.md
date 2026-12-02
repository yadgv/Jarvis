---
type: code
area: skills
path: skills/claude_code.py
summary: "Claude Code by voice: coding jobs, new apps, and think_hard (one hard question on his Claude plan, asks first)"
aliases: [claude_code.py]
tags: [code, skills]
updated: 2026-12-02
---
# skills/claude_code.py

Hand coding jobs to Claude Code by voice: "Hikari, ask Claude Code to fix the timer bug".

## Docstring (more)
Idea from OpenLive (github.com/katipally/openlive, Apache-2.0), which
voice-drives coding agents. Runs the `claude` command line in print mode
(`claude -p`) inside one of the folders in CLAUDE_CODE_PROJECTS, in the
background. When it finishes Hikari says a short summary, and the full answer
goes to Telegram if the bot is set up.

Like email replies, a task only starts after Hikari has read it back and you
said yes in a later turn. Needs Claude Code installed and signed in
(docs.claude.com/claude-code).

"Build me a pomodoro timer app" makes a new folder in Documents/Jarvis apps
and has Claude Code build a small app or web page there (one index.html when
it can, so it just opens in the browser). When it's done Hikari opens it, and
the folder becomes a project, so "add a dark mode to my pomodoro app" works
later.

"Think hard about ..." (think_hard) sends one question to `claude -p` in an empty
memory/think folder (no tools, max 3 turns, CLAUDE_THINK_TIMEOUT 100 s). Asks first
(paid.ask_first), runs on a yes in a later turn; FOLLOW_UPS keeps the tool for that
turn. skills.route runs it directly when THINK matches (his yes/no while one waits is caught there too: yes runs the stored question with confirmed=True and the answer is spoken as is, no free model in between; the waiting question is kept in memory/think_pending.json so a restart doesn't lose it; one ask per turn, no loop), and llm skips the cache and local model for it, so a free model can't just answer (Dec 2 hub bug). ANTHROPIC_API_KEY is stripped from the child env so it bills his Claude plan,
not the API (code tasks too). Hub: forwards to the PC as usual; when the PC is off it
answers with the free brain and says it couldn't use Claude.

## Public names
- `plan_task`
- `plan_app`
- `start_task`
- `status`

## Uses
`skills`

## Tests
`tests/test_claude_code.py`

## Lines
276

Part of [[Skills]]
