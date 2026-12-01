---
type: code
area: skills
path: skills/canvas.py
summary: "Canvas (the school's course site): class files into his folders, study notes on them, and what's due"
aliases: [canvas.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/canvas.py

Canvas (the school's course site): class files into his folders, study notes on them, and what's due.

## Docstring (more)
His school doesn't allow Canvas access tokens, so Hikari signs in the way a
person does: "sign in to Canvas" opens a browser window (Edge, through
Playwright) on the Canvas page; he logs in there once, school login and
2-step code included. Hikari keeps that sign-in (the browser's cookies, in
memory/canvas_profile) and uses it to read the same pages Canvas's own site
reads (/api/v1/...). When it runs out, he's asked to sign in again.

    "Sign in to Canvas"                      once (and when it expires)
    "What classes do I have on Canvas?"
    "Download my Thermodynamics files"       -> Documents/School/<class>/<module>/...
    "...and write notes on them"             -> "<file> - notes.md" beside each, plus a class overview
    "What's due this week?"                  (also works from the Canvas calendar feed link, no sign-in)

Setup: pip install playwright (it uses the Edge already on the PC). The
Canvas address goes in .env as CANVAS_URL, or just tell Hikari
("my Canvas is learn.example.ca").

## Public names
- `base_url`
- `feed_url`
- `SignInNeeded` (class)
- `signed_in`
- `canvas_sign_in`
- `canvas_setup`
- `canvas_courses`
- `school_folder`
- `canvas_download`
- `canvas_notes`
- `due_list`
- `canvas_due`
- `briefing_line`

## Uses
`brain`, `skills`

## Tests
`tests/test_canvas.py`

## Lines
529

Part of [[Skills]]
