---
type: code
area: skills
path: skills/habits.py
summary: "Habits and goals, tracked by voice"
aliases: [habits.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/habits.py

Habits and goals, tracked by voice. Works with no AI and no internet.

## Docstring (more)
- Habits: "track a habit: workout", "I did my workout", "skipped reading today".
  Each day is logged, so Hikari knows your streak and your week.
- Goals: "new goal: read 12 books", "add 1 to read 12 books", "how are my goals".
- Evening check-in (HABIT_CHECKIN_TIME): asks about any habit not ticked off today.
- Weekly recap (HABIT_RECAP_DAY at the check-in time): how the week went.

Saved in memory/habits.json:
  {"habits": {name: {"added": date, "days": {date: true/false}}},
   "goals": {name: {"target": n, "done": n, "unit": str, "added": date}},
   "asked": {"checkin": date, "recap": date}}

## Public names
- `streak`
- `best_streak`
- `add_habit`
- `remove_habit`
- `check_in`
- `habit_status`
- `weekly_recap`
- `add_goal`
- `goal_progress`
- `parse`
- `due_prompts`
- `start`

## Uses
`brain`, `skills`

## Tests
`tests/test_habits.py`

## Lines
346

Part of [[Skills]]
