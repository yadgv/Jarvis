---
type: code
tags: [code, hub]
summary: "Sums, percents, square roots and unit conversions (length, mass, volume, speed, C/F) the hub answers itself, offline and instant"
updated: 2026-12-15
path: hub/offline_math.py
area: hub
aliases: [offline_math.py]
---
# hub-offline_math

`hub/offline_math.py`: `answer(text)` -> spoken reply or None. Called first-ish in `fixed_command` ([[hub-nano_hub]]), so it works with no internet and skips the brain. Only whole sentences that are clearly a sum or conversion; arithmetic through an AST walker (no eval, power capped).
