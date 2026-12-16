---
type: code
area: skills
path: skills/images.py
summary: "Pictures from a sentence (Muse Image parity), free only: Cloudflare FLUX schnell if keys, else Pollinations keyless; saved to Pictures/Hikari"
aliases: [images.py]
tags: [code, skills]
updated: 2026-12-16
---
# skills/images.py

Pictures from a sentence, free only: Cloudflare Workers AI FLUX schnell when CLOUDFLARE_API_TOKEN/ACCOUNT_ID are set, else Pollinations' keyless endpoint (throttled, may watermark). Saved to Pictures/Hikari, opened, or sent to Telegram (`to_phone`).

## Public names
- `make_image` (background job)
- `parse(t)`: plain picture requests ("make me a cat picture", "draw a cat", "generate an image of a cat") -> `make_image` with no model, called from `brain/offline.py`; diagrams/wiring/graphs/"picture of my screen" are left to the whiteboard and screen tools. From Telegram it adds `to_phone`.
- `why(e)`: spoken failure reason (busy/429, key refused, down, too slow, no internet).

## Lines
107

**Dec 16:** `draw(prompt, size)` -> (bytes, reasons) and `folder(sub)` for other skills (deck pictures).

Part of [[Skills]]
