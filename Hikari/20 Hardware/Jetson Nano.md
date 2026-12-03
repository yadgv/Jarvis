---
type: note
tags: [hardware, hub]
summary: "2GB, JetPack 4, user `ziad@ziad-desktop`. Runs the [[Room hub]]."
updated: 2026-12-03
---
# Jetson Nano

2GB, JetPack 4, user `ziad@ziad-desktop`. Runs the [[Room hub]].
- Wi-Fi: TP-Link AX900 USB (RTL8851BU), driver `rtl8851bu` built with ARCH=arm64, udev rule + usb_modeswitch
- Bluetooth hci0 up but can't scan
- No curl: use wget
- Dec 3: never `apt upgrade` (kernel change breaks the RTL8851BU Wi-Fi driver). install_nano.sh adds the Tegra hardware watchdog (`/etc/systemd/system.conf.d/hikari-watchdog.conf`, RuntimeWatchdogSec=30) and the service watchdog; re-run it once to apply. Replaces the Pi 3 watchdog idea (D3).
