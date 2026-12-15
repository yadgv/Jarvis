---
type: code
area: skills
path: skills/study.py
summary: "Study mode: quizzes from his own notes, Pomodoro sessions and focus nudges"
aliases: [study.py]
tags: [code, skills]
updated: 2026-12-15
---
# skills/study.py

Study mode: quizzes from his own notes, Pomodoro sessions and focus nudges.

## Docstring (more)
"Quiz me on my thermo notes"          questions made from the file, one at a time
    "Quiz me on the questions I got wrong" the ones missed before (saved)
    "Start a Pomodoro" / "study for an hour"  25 min focus, 5 min break, repeated
    "Stop the Pomodoro" / "how long left?"

During focus time, if YouTube, Instagram, TikTok, Reddit, Netflix or Twitch
is the window in front, Hikari nudges him back to work (at most every couple
of minutes). The quiz questions come from the free models.

## Public names
- `quiz_me`
- `quiz_next`
- `distracted`
- `session_done_line`
- `pomodoro`

## Uses
`brain`, `skills`

## Tests
`tests/test_study.py`

## Lines
270

Part of [[Skills]]

Dec 15: spaced review (Leitner). `flashcards.json` cards carry `box`/`due` (INTERVALS 1,2,4,7,15,30 days): right = up a box, wrong = box 0 (tomorrow). `add_flashcard` tool (one or many cards, optional deck); `quiz_me due=true` ('quiz my flashcards') asks only due cards; `missed=true` asks box-0 cards; [[skills-briefing]] says how many are due.
