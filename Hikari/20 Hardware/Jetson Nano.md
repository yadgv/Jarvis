---
type: note
tags: [hardware, hub]
summary: "2GB, JetPack 4, user `ziad@ziad-desktop`. Runs the [[Room hub]]."
updated: 2026-12-09
---
# Jetson Nano

Dec 9: a **second Nano 2GB** can be Hikari's helper (local brain, speech-to-text, Telegram standby), linked to the main hub by an Ethernet cable: `hub/HELPER.md`, [[hub-helper_node]].

2GB, JetPack 4, user `ziad@ziad-desktop`. Runs the [[Room hub]].
- Wi-Fi: TP-Link AX900 USB (RTL8851BU), driver `rtl8851bu` built with ARCH=arm64, udev rule + usb_modeswitch
- Bluetooth hci0 up but can't scan
- No curl: use wget
- Dec 3: never `apt upgrade` (kernel change breaks the RTL8851BU Wi-Fi driver). install_nano.sh adds the Tegra hardware watchdog (`/etc/systemd/system.conf.d/hikari-watchdog.conf`, RuntimeWatchdogSec=30) and the service watchdog; re-run it once to apply. Replaces the Pi 3 watchdog idea (D3).
- Dec 4: Wi-Fi died after an update dropped the `8851bu` module (rebuilt by hand). install_nano.sh now `apt-mark hold`s the `nvidia-l4t-kernel*` + bootloader packages and installs `wifi-driver-check.service` (`hub/wifi_driver_check.sh` -> `/usr/local/sbin/hikari-wifi-check`): at boot, if `modinfo 8851bu` fails it rebuilds from `~/rtl8851bu` (`make ARCH=arm64 && make install`) and loads it. Keep `~/rtl8851bu`. Log: `journalctl -u wifi-driver-check`. To upgrade the kernel on purpose: `sudo apt-mark unhold` those packages, upgrade, reboot (the check rebuilds).
- Dec 4: `nvidia-l4t-bootloader` 32.7.6 postinst fails on this Nano ("Procedure for bootloader update FAILED") and blocks apt. Fix: move `/var/lib/dpkg/info/nvidia-l4t-bootloader.postinst` aside, `sudo dpkg --configure -a`, keep it held. install_nano.sh now warns and continues on apt errors.
