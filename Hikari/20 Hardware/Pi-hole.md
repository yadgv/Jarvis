---
type: guide
tags: [hardware, network, pi, pihole]
summary: "Pi-hole (network-wide ad blocker) on the Raspberry Pi 3: setup steps, router DNS, how it fits with the Jetson hub"
updated: 2026-12-05
status: in-progress
---
# Pi-hole setup

**Pi:** Pi 3 (already planned as watchdog; Pi-hole is light and can share it). Pi 4 stays for LED strips.
**Wire it:** Ethernet to the router if possible (DNS for the whole house runs through it).

## Steps (one command at a time)
1. Flash **Raspberry Pi OS Lite (64-bit)** with Raspberry Pi Imager. In its settings: hostname `pihole`, user `ziad`, enable SSH, Wi-Fi only if no cable.
2. From the PC: `ssh ziad@pihole.local`
3. Find its IP: `hostname -I`
4. Fix the IP: in the router app, add a **DHCP reservation** for the Pi (easier than editing the Pi).
5. Update: `sudo apt update && sudo apt full-upgrade -y`
6. Install: `curl -sSL https://install.pi-hole.net | bash` (accept defaults; upstream DNS = Cloudflare or Quad9).
7. Set web password: `sudo pihole setpassword`
8. Dashboard: `http://<pi-ip>/admin`
9. Router: set **DNS server = Pi IP** (LAN/DHCP settings). Leave no second DNS, or ads leak through.
10. Test on a device: reconnect Wi-Fi, open `http://<pi-ip>/admin` and watch queries appear.

## Fits with Hikari
- Jetson hub and PC just use it as DNS like any device. No port clashes (Pi-hole is on its own Pi).
- If Hikari/hub APIs break (Groq, Fish, Aladhan, iCloud), check the Pi-hole Query Log and allowlist the domain: `pihole allow <domain>`.
- Watchdog idea later: hub pings the Pi; if DNS dies, Hikari says so.
- If the Pi dies, the house loses internet: fix = set router DNS back to automatic.

## Status
- 2026-12-05: guide written, not installed yet.
