---
type: plan
tags: [plan, workflow, ai]
summary: "How Claude and Gemini (Antigravity CLI, Jules) split work on Hikari"
updated: 2026-12-03
---
# Claude and Gemini

ziad has Google AI Pro: Antigravity CLI `agy` (~1,500 requests/day) and Jules (100 tasks/day, opens PRs). Both agents follow [[AI Start Here]]; rules files: `CLAUDE.md`, `GEMINI.md`, `AGENTS.md` (Jules).

## Who does what
| Gemini (agy / Jules) | Claude |
|---|---|
| Whole-repo reads, long logs, summaries, research | Tricky multi-file features (brain, audio, wake word) |
| Tests, docstrings, vault/code-note updates | Hard bugs |
| Small, well-described fixes and refactors | Hub / Jetson design choices |
| Chores: rename, lint, README | Review of risky Gemini PRs |
| Work when Claude's usage runs out | Anything Gemini failed at once |

Rule of thumb: if it fits in two sentences with clear done-criteria, Gemini first.

## How it connects
- Claude calls Gemini through the `gemini-cli` MCP tool (installed on the PC; uses `agy`). `agy -p` headless needs command permission, so prefer the MCP tool.
- Ask ziad before sending repo files to Gemini.
- Each agent: own branch (`claude/...` or `gemini/...`) and a PR. Claude turns on GitHub auto-merge right away and stops (see [[AI Start Here]] Merging). Gemini/Jules PRs wait for a Claude review, then Claude merges (Dec 3). One agent per branch.
- [[Handoff]] holds the current task; whoever stops writes it, whoever starts reads it.
