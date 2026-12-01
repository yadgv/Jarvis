---
type: code
area: skills
path: skills/cad.py
summary: "3D printable parts: 'Hikari, make me a phone stand' writes an OpenSCAD file"
aliases: [cad.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/cad.py

3D printable parts: "Hikari, make me a phone stand" writes an OpenSCAD file.

## Docstring (more)
A big free model on Groq (WHITEBOARD_MODELS) writes OpenSCAD code for the
part, in millimetres, with the sizes as named variables at the top so they're
easy to tweak. Hikari saves it in Documents/Jarvis 3D, and if OpenSCAD is
installed (openscad.org, free) he also exports an STL ready for the slicer,
puts a preview picture on the whiteboard, and opens the file in OpenSCAD.
"Make it 10 mm taller" changes the last part.

## Public names
- `clean`
- `design`
- `make_3d_model`

## Uses
`brain`, `skills`

## Tests
`tests/test_cad.py`

## Lines
306

Part of [[Skills]]

A `change` ("add ventilation") rewrites the last part's file instead of saving a "(2)" copy. If Documents refuses the write (OneDrive / Controlled Folder Access on ziad's PC gives Errno 2), parts go to `~/Jarvis 3D`, and that folder is tried first after that.
