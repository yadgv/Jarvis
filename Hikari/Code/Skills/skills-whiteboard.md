---
type: code
area: skills
path: skills/whiteboard.py
summary: "The whiteboard: Hikari draws a diagram and talks you through it step by step"
aliases: [whiteboard.py]
tags: [code, skills]
updated: 2026-12-26
---
# skills/whiteboard.py

The whiteboard: Hikari draws a diagram and talks you through it step by step.

## Docstring (more)
"Show me how to wire a servo to my Arduino" opens a window with a labelled
drawing (board, pins, wires, parts). Each step lights up its own wires while
he explains it; say "next step", "go back" or "step 3" (or click), and ask for
changes ("use pin 6 instead") to redraw it. Works for circuits, flowcharts,
how things connect, and so on.

Idea from Clicky (github.com/farzaa/clicky), which draws on a canvas while it
explains. Here a big free model on Groq (WHITEBOARD_MODELS in config.py) only
describes the parts, pins and wires as JSON, and skills/diagram.py draws them
from accurate templates (a real Arduino Uno layout, part cards, wires on their
own lanes); Claude only if the free ones fail. The page is served on
this PC only (127.0.0.1) and shown in an app window (Edge/Chrome) or the browser.

## Public names
- `parse`
- `draw`
- `set_step`
- `url`
- `show_svg`
- `window_open`
- `opacity`
- `open_window`
- `vague`
- `show_diagram`
- `clear`
- `reopen`
- `whiteboard_step`

## Uses
`brain`, `skills`

## Tests
`tests/test_whiteboard.py`

## Lines
860

Part of [[Skills]]

Dec 2: violet/gold Ultron look from [[theme]] (was cyan, then amber).

- Dec 26: show_diagram topic/change/source accept null (Groq gpt-oss sent source: null and the call was refused twice).
