---
type: code
tags: [code, hub]
summary: "Notices the cable/Wi-Fi coming back after a drop and clears what was resting because of it"
updated: 2026-12-27
path: hub/net_watch.py
area: hub
aliases: [net_watch.py]
---
# hub-net_watch

`hub/net_watch.py`: `NetWatch.step()` every 2 s (thread `net-watch` in [[hub-nano_hub]], both roles). Reads eth0's carrier (split hub only) and checks the far end every 10 s: AI Nano = internet (through the camera Nano), camera Nano = the AI Nano's port 47332. After a drop, once the far end answers, `Hub._net_back` clears the other Nano's 30 s rest (`_peer_down`, `phone_api.PROXY`), the Fish voice's rest (up to 10 min; key/credits rest stays), free brains' 1 min rest (429s stay) and the helper's, and looks for the PC again.

`on_down` (Dec 27) runs once when a drop starts: `Hub._net_down` (not on the camera Nano).

Log lines: `network: cable unplugged`, `network: back after Ns`, `network: still nothing Ns after the cable went in` (then it's the address/route, not Hikari: check `nmcli dev` on both).

Test: tests/test_net_watch.py.
