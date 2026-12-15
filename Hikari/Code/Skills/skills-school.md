---
type: code
area: skills
path: skills/school.py
summary: "Exam countdown from Canvas, study-time stats, evening 'due tomorrow' heads-up"
aliases: [school.py]
tags: [code, skills]
updated: 2026-12-15
---
# skills/school.py

- `exam_countdown`: tests/quizzes/midterms/exams from [[skills-canvas]] `due_list` (60 days), optional subject filter, days left.
- `study_stats`: focused minutes today / week / month from memory/study_log.json (written by [[skills-study]] Pomodoro focus rounds, even cut short).
- Evening heads-up at SCHOOL_HEADSUP_HOUR (18, 0 = off): anything due by end of tomorrow, spoken + Telegram, once a day (memory/school_headsup.json).
- Weekly review gets a study-time line ([[skills-weekly_review]]).

Tests: tests/test_screen_time_school.py.

Part of [[Skills]]
