---
type: code
area: skills
path: skills/lecture_notes.py
summary: "Lecture and meeting notes: Hikari listens to a class or a call, then writes a summary and the to-dos into Documents/School"
aliases: [lecture_notes.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/lecture_notes.py

Lecture and meeting notes: Hikari listens to a class or a call, then writes a summary and the to-dos into Documents/School.

## Docstring (more)
"Take notes on this lecture"               (listens with the mic)
    "Take notes on this Thermo lecture"        -> School/Thermo/Notes/...
    "Take notes on this call"                  (records the computer's sound too: Zoom, Teams)
    "Stop taking notes" / "that's the end of the class"
    "Are you still taking notes?"

While it listens, every minute of sound is turned into text with the local
Whisper (free, on the PC) and added to "<date> <title> - transcript.txt", so a
crash or a closed laptop loses at most a minute. When he says stop, the free
models (Groq first; Claude only last, and only after he says yes) write
"<date> <title> - notes.md": summary, key points, to-dos and dates.
If no model can be reached, the transcript is kept and "summarize my last
notes" makes the notes later.

## Public names
- `school_folder`
- `summarize`
- `start_notes`
- `stop_notes`
- `summarize_notes`
- `notes_status`

## Uses
`audio`, `brain`, `skills`

## Tests
`tests/test_lecture_notes.py`

## Lines
375

Part of [[Skills]]
