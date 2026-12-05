---
type: code
area: root
path: govee.py
summary: "Govee Wi-Fi lights (e.g"
aliases: [govee.py]
tags: [code, root]
updated: 2026-12-05
---
# govee.py

Govee Wi-Fi lights (e.g. the H6004 bulb): on/off, brightness and colour.

## Docstring (more)
Used by PC Hikari (skills/govee.py) and the room hub (hub/nano_hub.py), so it
needs only the standard library and runs on Python 3.8.

Two ways in, tried in this order:
  1. LAN control: UDP on the home network. Free, instant, works with no internet.
     Turn it on per light in the Govee Home app: the light > settings (gear) > LAN Control.
  2. The Govee cloud API: free key from the Govee Home app (Profile > Settings >
     Apply for API Key; it's emailed). Put it in .env as GOVEE_API_KEY.

Optional settings (environment / .env):
  GOVEE_IP       the light's address, if finding it on the network doesn't work
  GOVEE_API_KEY  the cloud key (only needed if LAN control isn't available)

## Public names
- `local_ip`
- `scan`
- `lan_ip`
- `lan_send`
- `cloud_device`
- `cloud_send`
- `cloud_state`
- `cloud_did_it`
- `control`
- `parse`
- `handle`

## Notes
Cloud control can time out while the light still switches. Before saying "the light didn't answer", `control` reads `/device/state` (2 tries) and says done if the change shows.

## Tests
`tests/test_govee.py`

## Lines
274

Part of [[PC Hikari]]
