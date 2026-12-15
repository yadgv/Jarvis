---
type: code
area: hub
path: hub/hub_search.py
summary: "Hub chat brain searches the web first for live facts (scores, prices, 'latest'), like the PC's brain/fresh.py"
aliases: [hub_search.py]
tags: [code, hub]
updated: 2026-12-15
---
# hub/hub_search.py

When [[brain-fresh]] `needs_search` says a question is about things that change, [[hub-nano_hub]] FreeBrain.think adds free DuckDuckGo HTML results (no key, requests only, py3.8) to the system prompt as data. No results = the model is told to say it couldn't check. Log: `[fresh] hub search`.

Tests: tests/test_hub_search.py.

Part of [[Hub code MOC]]
