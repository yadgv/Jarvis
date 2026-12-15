---
type: code
tags: [code, hub]
summary: "Swaps fake action claims ('Shutting down now, sir') from the hub's tool-less chat brain for one honest line"
updated: 2026-12-15
path: hub/honesty.py
area: hub
aliases: [honesty.py]
---
# hub-honesty

`hub/honesty.py`: `fix(reply)` -> `(text, changed)`. The hub's [[hub-nano_hub]] `FreeBrain` has no tools, so any sentence saying an action was done or is happening now (shut down, pause, add, send, turn on...) is replaced by `HONEST` once; questions and "I'm starting to..." are kept. Logs `honesty: dropped an action claim from <model>`. PC side: `brain/llm.py` `_CLAIM` covers the same verbs ("I'm pausing the video now") and re-asks the model to call the tool ([[brain-llm]]). Tests: tests/test_honesty.py.
