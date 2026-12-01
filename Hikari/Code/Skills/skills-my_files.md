---
type: code
area: skills
path: skills/my_files.py
summary: "Answers from his own files (RAG): class files, lecture notes and Hikari's memory"
aliases: [my_files.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/my_files.py

Answers from his own files (RAG): class files, lecture notes and Hikari's memory.

## Docstring (more)
"What did my Thermo notes say about entropy?"
    "Check my files: when is the Statics midterm?"
    "What do I have on heat exchangers?"
    "Re-index my files"

Everything under Documents/School (Canvas downloads, lecture notes) plus
RAG_FOLDERS in config.py is cut into short passages, each turned into an
embedding (a list of numbers that captures its meaning) by a free model on this
PC, and kept in memory/rag.sqlite3. A question pulls the closest passages, and
the brain that's answering (Groq first, Claude last and only after asking)
answers from them, naming the file each part came from.

Embeddings, best available first:
  1. Ollama's nomic-embed-text   (ollama pull nomic-embed-text, about 270 MB)
  2. fastembed's bge-small       (python3.13 -m pip install fastembed, about 70 MB)
  3. none: plain keyword search, so it still works with nothing installed.
New and changed files are picked up every few minutes in the background.

## Public names
- `school_folder`
- `folders`
- `db_path`
- `embedder`
- `index_file`
- `index_all`
- `start`
- `search`
- `source_name`
- `search_my_files`
- `reindex_my_files`

## Uses
`brain`, `skills`

## Tests
`tests/test_my_files.py`

## Lines
441

Part of [[Skills]]
