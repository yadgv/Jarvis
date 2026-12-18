---
type: code
area: root
path: deals.py
summary: "Deal finder core (PC + hub, py3.8): spot 'find me a deal on X' / 'find this', free DuckDuckGo search of Canadian stores, page prices, best 3, phone message"
aliases: [deals.py]
tags: [code, root, hub, shopping]
updated: 2026-12-17
---
# deals.py

`wants(text)` -> (item, use_camera) or None ("find this file", price-watch asks excluded). `identify(look)` names a held object via a free vision callback (IDENTIFY_Q). `find(item, search, fetch, budget)`: 3 queries ("price Canada", "deal sale Canada", "site:.ca"), skips non-shops, on-topic check, reads up to 8 pages in parallel for a price (JSON-LD / itemprop / og, else first $), then `pick`: one per store, drop < 35% of median (accessories) and over budget, Canadian first, cheapest first. `message` = phone text with links; `spoken` = one sentence. `search_html` = DuckDuckGo HTML (hub; PC uses research._search). Never buys.

Used by [[skills-deal_finder]] (PC) and [[hub-nano_hub]] `_deals_cmd`. Tests: tests/test_deals.py.

- Dec 17: `wants()` drops "and send them to my phone" / "and open them" from the search words.
