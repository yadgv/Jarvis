---
type: code
area: skills
path: skills/documents.py
summary: "Real documents from a sentence: Word, PowerPoint, Excel (with a chart) and PDF"
aliases: [documents.py]
tags: [code, skills]
updated: 2026-12-16
---
# skills/documents.py

Real documents from a sentence: Word, PowerPoint, Excel (with a chart) and PDF.

## Docstring (more)
"Make slides on my thermo notes", "write me a cover letter as a Word doc",
"put my marks in a spreadsheet with a graph", "make a PDF study sheet for
Digital Systems". A big free model on Groq (WHITEBOARD_MODELS) plans the
content as JSON; python-docx, python-pptx, openpyxl and fpdf2 build the file,
so nothing clicks through Office. Saved in Documents and opened.

Charts: "graph my marks" pops the chart up on the whiteboard window (drawn by
skills/diagram.render_chart), and can save it to Excel too.

## Public names
- `plan`
- `parse`
- `build_word`
- `pick_theme`
- `build_slides`
- `build_excel`
- `build_pdf`
- `last`
- `make`
- `open_office_files`
- `find_doc`
- `import_pptx`
- `import_docx`
- `restyle_document`
- `write_script`
- `make_document`
- `show_chart`

## Uses
`brain`, `skills`

## Tests
`tests/test_documents.py`

## Lines
873

**Dec 16 (wave 4):** `add_deck_images` tool: one free AI picture per content slide (max 6, [[skills-images]] `draw`), saved in Pictures/Hikari/<deck title>, slide layout switches to text left + picture right; Hikari's own deck is rebuilt in place, his own as a copy (`_save_rebuilt`, shared with restyle). Runs in the background.

Part of [[Skills]]
