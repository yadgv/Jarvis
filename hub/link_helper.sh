#!/usr/bin/env bash
# Run once on the MAIN room hub after plugging an Ethernet cable from it to the helper Nano.
# Shares the main hub's Wi-Fi with the helper over the cable (NetworkManager "shared": DHCP + internet),
# so the helper needs no Wi-Fi adapter. Undo: sudo nmcli con delete hikari-helper
#   bash ~/Jarvis/hub/link_helper.sh            (eth0 is the Nano's Ethernet port)
set -euo pipefail
IF="${1:-eth0}"
if ! nmcli -t -f NAME con show | grep -qx hikari-helper; then
  sudo nmcli con add type ethernet ifname "$IF" con-name hikari-helper ipv4.method shared ipv6.method ignore \
    connection.autoconnect yes >/dev/null
fi
sudo nmcli con up hikari-helper >/dev/null && echo "Cable link up on $IF: the helper Nano gets internet through this hub."
nmcli -t -f IP4.ADDRESS dev show "$IF" | head -1
