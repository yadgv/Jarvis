---
type: code
area: root
path: gui.py
summary: "HIKARI corner widget: a small orb of particles that sits on top of your other windows in the top-right corner of the screen"
aliases: [gui.py]
tags: [code, root]
updated: 2026-12-01
---
# gui.py

HIKARI corner widget: a small orb of particles that sits on top of your other windows in the top-right corner of the screen.

## Docstring (more)
python gui.py          (or: python main.py --gui)

- Click the orb to talk (no wake word needed); click again while he's
  speaking to stop him. "Hey Hikari" keeps working as usual.
- Drag the orb to move it.
- While you talk to him a panel slides out next to the orb with what you
  said, his reply and a box to type in. It tucks away again when he's done.
- Right-click the orb for: type a message, Settings (voice, colours, size,
  text box, wake word, microphone and more; saved for next time), move back
  to the corner, quit. Click the panel to open the text box; Esc closes it.
- From any app: Ctrl+Alt+J types to him (again puts the box away), Ctrl+Alt+H
  shows or hides the whole text panel. Change them in Settings > Look.

The orb is silver while standing by, green while listening, amber while
thinking and blue while speaking, and it moves with the voice.

Uses tkinter, which comes with Python on Windows and is one apt package on a
Pi (sudo apt install python3-tk). If it can't open, the reason is printed in
the terminal.

## Public names
- `Orb` (class)
- `JarvisWidget` (class)
- `RippleWindow` (class)
- `run_voice_loop`
- `start`
- `launch`

## Uses
`brain`, `skills`

## Lines
1045

Part of [[PC Hikari]]
