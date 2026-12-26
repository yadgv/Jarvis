---
type: code
area: root
path: room_hub.py
summary: "The PC side of the room hub (the Jetson Nano speaker, hub/nano_hub.py)"
aliases: [room_hub.py]
tags: [code, root]
updated: 2026-12-26
---
# room_hub.py

The PC side of the room hub (the Jetson Nano speaker, hub/nano_hub.py).

## Docstring (more)
The hub hears "Hey Hikari", turns speech into text and asks the PC Hikari
here when the PC is on. When the PC is off it answers on its own with the
free brains.

  UDP  HUB_PORT+1  the hub broadcasts "JARVIS_HUB?" and we answer "JARVIS_PC <port>"
  HTTP HUB_PORT    POST /pair   first hub to ask gets a token (and the free API
                                keys, so it can answer while the PC is off)
                   GET  /ping   is the PC up?
                   POST /ask    {"text": "..."} -> {"reply": "..."}   (needs the token)

Only addresses on the home network are answered. The paired hub is saved in
memory/room_hub.json; delete that file to pair a new one. Windows asks once
whether Python may use the network: choose Allow (private networks).

## Public names
- `port`
- `is_home_address`
- `free_keys`
- `pair`
- `token_ok`
- `ask`
- `start`
- `claim_wake` (Dec 7: tell the hub we heard the wake word, so it stays quiet)

## Uses
`brain`

## Tests
`tests/test_room_hub.py`

## Lines
202

Dec 15: `/pair` and `/keys` also send `lessons` (from [[brain-lessons]]) so the hub follows his corrections.

Part of [[PC Hikari]]

Dec 2: `/pair` and `/keys` also send `facts` (last 300 saved facts) so the hub knows about ziad; `POST /stats` returns the PC request log for the phone Stats page.
Dec 2 (heartbeat): every 15 s POSTs `/pc-alive` to the hub's phone API (47332) with the pairing token. Hub address learned from its requests or UDP broadcast (`remember_hub`, saved in room_hub.json as `hub`), or `HUB_ADDRESS`.

Dec 3: `/ask` answers `{"ignored": true}` when the text is the PC's own recent speech ([[audio-echo]]).

Dec 8: `FREE_KEYS` gains `ICLOUD_CALENDAR`; a test keeps every `*_API_KEY`/`*_TOKEN` in .env.example (except Claude/Fish) in `FREE_KEYS`.
Dec 8: `push_news(text)`: lines sent with the next heartbeat (`news`) for the hub's activity log (self-upgrade results). `HUB_GITHUB_TOKEN` added to FREE_KEYS.
Dec 26: Lock-in app phrases go through [[lockin_link]].
