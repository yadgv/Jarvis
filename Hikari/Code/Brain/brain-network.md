---
type: code
area: brain
path: brain/network.py
summary: "Is the internet up? Answers in well under a second and remembers the answer for a few seconds, so Hikari never sits through a 10 second timeout to fin"
aliases: [network.py]
tags: [code, brain]
updated: 2026-12-01
---
# brain/network.py

Is the internet up? Answers in well under a second and remembers the answer for a few seconds, so Hikari never sits through a 10 second timeout to find out the wifi is down. With no internet he still does the basics (brain/offline.py).

## Public names
- `online`
- `recheck`
- `mark_offline`
- `is_network_error`

## Lines
92

Part of [[Brain MOC]]
