---
type: code
area: hub
path: hub/free_brains.py
summary: "Hub's free cloud brains (incl. SambaNova, Cloudflare) with hedged requests: 2nd brain asked after 2.5 s"
aliases: [free_brains.py]
tags: [code, hub, brain]
updated: 2026-12-09
---
# hub/free_brains.py

`FREE` table (moved out of [[hub-nano_hub]]) and `first_reply(messages, keys, rest)`: asks brains in order; if one hasn't answered in `HEDGE_AFTER` (2.5 s) the next is asked too (max 2 in flight), first reply wins; failures rested (5 min on 429, else 1 min). Used by `FreeBrain.think` and [[hub-helper_node]] standby. Cloudflare's URL needs `CLOUDFLARE_ACCOUNT_ID`.
