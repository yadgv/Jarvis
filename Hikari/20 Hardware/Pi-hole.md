---
type: guide
tags: [hardware, network, pi, pihole]
summary: "Pi-hole (network-wide ad blocker) on the Raspberry Pi 3: setup steps, router DNS, how it fits with the Jetson hub"
updated: 2026-12-05
status: in-progress
---
# Pi-hole setup

**Pi:** Pi 3 (free since the watchdog idea was dropped). Pi 4 stays for LED strips.
**Wire it:** Ethernet to the router if possible (DNS for the whole house runs through it).

## Steps (one command at a time)
1. Flash **Raspberry Pi OS Lite (64-bit)** with Raspberry Pi Imager. In its settings: hostname `pihole`, user `ziad`, enable SSH, Wi-Fi only if no cable.
2. From the PC: `ssh ziad@pihole.local`
3. Find its IP: `hostname -I`
4. Fix the IP: gateway admin `http://10.0.0.1` > Connected Devices > **Add Device with Reserved IP** (Pi's MAC).
5. Update: `sudo apt update && sudo apt full-upgrade -y`
6. Install: `curl -sSL https://install.pi-hole.net | bash` (accept defaults; upstream DNS = Cloudflare or Quad9).
7. Set web password: `sudo pihole setpassword`
8. Dashboard: `http://<pi-ip>/admin`
9. **Rogers Xfinity Gateway (Gen 3) can't change DNS or turn off DHCP** (locked by Rogers). So set DNS = Pi IP **per device**: PC (Windows network adapter > IPv4 DNS), iPhone (Wi-Fi > (i) > Configure DNS > Manual; home Wi-Fi only), Jetson (nmcli). Whole-house later only via bridge mode + own router (breaks Ignite TV if used).
10. Test on a device: reconnect Wi-Fi, open `http://<pi-ip>/admin` and watch queries appear.

## Extras (approved Dec 4)
11. **Backup DNS:** PC Alternate DNS / iPhone 2nd server = `1.1.1.1`. Internet survives a dead Pi; some ads leak.
12. **Bigger list:** dashboard > Lists > add `https://cdn.jsdelivr.net/gh/hagezi/dns-blocklists@latest/domains/pro.txt`, then `pihole -g`.
13. **Unbound** (own recursive DNS, no Cloudflare): `sudo apt install unbound -y` > `sudo curl -fsSL -o /etc/unbound/unbound.conf.d/pi-hole.conf https://raw.githubusercontent.com/yadgv/Jarvis/main/deploy/pihole/unbound-pi-hole.conf` > `sudo systemctl restart unbound` > test `dig pi-hole.net @127.0.0.1 -p 5335` > `sudo pihole-FTL --config dns.upstreams '["127.0.0.1#5335"]'`.
14. **Hub watchdog:** set `HUB_PIHOLE=10.0.0.173` in the Nano's `~/.jarvis-hub/keys.env`; `PiholeWatcher` ([[hub-hub_tasks]]) checks every 5 min, Telegram + log after 2 misses.
15. **Auto-update:** `sudo apt install unattended-upgrades -y` and `echo '0 4 * * 0 root /usr/local/bin/pihole -up' | sudo tee /etc/cron.d/pihole-autoupdate` (Sundays 4 AM).

## Fits with Hikari
- Jetson hub and PC just use it as DNS like any device. No port clashes (Pi-hole is on its own Pi).
- If Hikari/hub APIs break (Groq, Fish, Aladhan, iCloud), check the Pi-hole Query Log and allowlist the domain: `pihole allow <domain>`.
- If the Pi dies, devices using it lose internet: set their DNS back to automatic.

## Status
- 2026-12-04: installed on Pi 3 at 10.0.0.173 (ethernet, Wi-Fi off; gateway login failed so no reservation). PC + iPhone pointed at it.
- 2026-12-05: guide written, not installed yet.
