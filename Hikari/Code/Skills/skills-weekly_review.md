---
type: code
area: skills
path: skills/weekly_review.py
summary: "Weekly review: on demand, and Sunday 7 PM to his phone (free, no model for the phone copy)"
aliases: [weekly_review.py]
tags: [code, skills]
updated: 2026-12-15
---
# skills/weekly_review.py

Weekly review: how the week went and what's coming, every Sunday evening.

## Docstring (more)
"Weekly review" / "how did my week go?" / "review my week"

Gathers, for free (no model): how much he used Hikari and for what (jarvis.log),
habits and goals, flashcards due, next week's calendar and what's due on Canvas.
On demand the model turns it into a short spoken review. Every Sunday at
WEEKLY_REVIEW_HOUR the plain version goes to his phone (Telegram), once a week.

## Public names
- `WEEK` (route regex: 'plan my week', 'how did my week go'; merged from briefing.py's week plan, PR #312)
- `weekly_review`
- `gather`
- `usage`
- `due`
- `send`
- `start`

Tests: tests/test_pc_wave2.py. Data: memory/weekly_review.json (last week sent).

## Lines
152

Part of [[Skills]]
