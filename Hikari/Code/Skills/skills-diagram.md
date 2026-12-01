---
type: code
area: skills
path: skills/diagram.py
summary: "Turns a structured description of a diagram into a clean, readable SVG"
aliases: [diagram.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/diagram.py

Turns a structured description of a diagram into a clean, readable SVG.

## Docstring (more)
The model never draws. It only says *what* is there:

    {"title": "...", "kind": "wiring",
     "parts": [{"id": "servo", "type": "servo", "label": "SG90 servo"}],
     "wires": [{"from": "uno.5V", "to": "servo.V+", "step": 1, "label": "power"}],
     "steps": ["Connect ...", ...]}

    {"title": "...", "kind": "flowchart",
     "nodes": [{"id": "start", "text": "Wake up", "shape": "start"}, ...],
     "edges": [{"from": "start", "to": "coffee", "label": "", "step": 1}],
     "steps": [...]}

and this file draws it the same tidy way every time: an Arduino Uno with its
real header layout, cards for the other parts with their pins, and wires that
leave each pin on their own lane so they never run on top of each other.
Wires are colour coded (red power, black ground, distinct colours for signals)
and labelled in big text. Everything a step adds is in <g id="step-N">, so the
whiteboard can light up one step at a time.

## Public names
- `norm_uno_pin`
- `wire_colour`
- `plain`
- `render_wiring`
- `render_flowchart`
- `render_tree`
- `render_chart`
- `render`

## Uses
`brain`, `skills`

## Tests
`tests/test_diagram.py`

## Lines
579

Part of [[Skills]]
