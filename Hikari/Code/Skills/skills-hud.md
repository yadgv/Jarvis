---
type: code
area: skills
path: skills/hud.py
summary: "The whiteboard's holographic look: recolours the diagrams (drawn in light 'paper' colours by diagram.py and visuals.py) for a dark glass HUD, so the d"
aliases: [hud.py]
tags: [code, skills]
updated: 2026-12-02
---
# skills/hud.py

The whiteboard's holographic look: recolours the diagrams (drawn in light "paper" colours by diagram.py and visuals.py) for a dark glass HUD, so the drawing code stays the same and saved/exported pictures keep their colours.

## Docstring (more)
Lines become glowing violet, cards dark violet glass, text pale lavender;
the signal colours (wires, series) stay, a little brighter.

## Public names
- `theme`

## Tests
`tests/test_hud.py`

## Lines
97

Part of [[Skills]]

Dec 2: violet/gold Ultron look from [[theme]] (was cyan, then amber).
