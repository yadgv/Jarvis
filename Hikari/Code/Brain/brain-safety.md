---
type: code
area: brain
path: brain/safety.py
summary: "Safety checks borrowed from OpenJarvis (github.com/open-jarvis/OpenJarvis, Apache License 2.0, Copyright the OpenJarvis authors):"
aliases: [safety.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/safety.py

Safety checks borrowed from OpenJarvis (github.com/open-jarvis/OpenJarvis, Apache License 2.0, Copyright the OpenJarvis authors):

## Docstring (more)
- scan(): looks for prompt-injection tricks ("ignore your previous
  instructions", chat-template tags, shell commands, "send everything to
  http://...") in text that came from outside: emails, web pages, MCP tools.
  The patterns are copied from openjarvis/security/injection_scanner.py.
- LoopGuard: stops the model calling the same tool with the same input over
  and over, or bouncing between two tools, within one turn. Simplified from
  openjarvis/agents/loop_guard.py (warn once, then block).

## Public names
- `scan`
- `guard_content`
- `LoopGuard` (class)

## Tests
`tests/test_safety.py`

## Lines
176

Part of [[Brain MOC]]
