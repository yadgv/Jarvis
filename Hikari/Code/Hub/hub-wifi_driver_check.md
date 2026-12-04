---
type: code
tags: [hub, hardware]
summary: "Boot check that rebuilds the Nano's RTL8851BU Wi-Fi driver if a kernel update removed it"
updated: 2026-12-04
---
# hub/wifi_driver_check.sh

Files: `hub/wifi_driver_check.sh`, `hub/wifi-driver-check.service`. Installed by `install_nano.sh` (only if `~/rtl8851bu` exists) as `/usr/local/sbin/hikari-wifi-check` + `wifi-driver-check.service` (oneshot, before network-pre).

- `modinfo 8851bu` OK: modprobe, done.
- Missing: needs `~/rtl8851bu/Makefile` and `/lib/modules/$(uname -r)/build`; runs `make ARCH=arm64`, `make install`, depmod, modprobe.
- install_nano.sh also `apt-mark hold`s `nvidia-l4t-kernel*` + `nvidia-l4t-bootloader`.
- Log: `journalctl -u wifi-driver-check`. See [[Jetson Nano]].
