---
type: code
area: skills
path: skills/visuals.py
summary: "More whiteboard drawings: mind maps and timelines"
aliases: [visuals.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/visuals.py

More whiteboard drawings: mind maps and timelines.

## Docstring (more)
Like skills/diagram.py, the model only describes what to draw as JSON and
these functions lay it out neatly. Each one returns (svg, problems) and puts
every part that gets its own spoken step into a <g id="step-N"> group, so the
whiteboard draws them one by one while Hikari explains.

## Public names
- `render_mindmap`
- `render_timeline`
- `default_steps`
- `render`
- `render_plot`
- `render_forces`
- `render_circuit`

## Uses
`skills.diagram`

## Tests
`tests/test_visuals.py`

## Lines
589

Part of [[Skills]]
