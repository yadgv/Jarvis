---
type: code
area: skills
path: skills/deal_finder.py
summary: "PC deal finder: find_deals (item or camera), links to phone (Telegram), then asks to open them; open_deal_links opens all"
aliases: [deal_finder.py]
tags: [code, skills, shopping]
updated: 2026-12-15
---
# skills/deal_finder.py

Tools `find_deals` (item, budget, use_camera) and `open_deal_links`. Camera: picture from [[skills-camera]] `_picture` (PC cam, else hub), named by [[brain-vision]] (free only). Search via [[deals]]. Sends `deals.message` to Telegram, saves memory/deals_last.json, then the model asks "Want me to open them on the PC?". [[skills-registry]] `route()` sends deal asks straight to find_deals (camera look excluded) and his yes within 5 min (`offer_waiting`) straight to open_deal_links.

Part of [[Skills]]
