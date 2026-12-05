#!/usr/bin/env bash
# Boot check for the Nano's TP-Link AX900 Wi-Fi (RTL8851BU, out-of-tree module 8851bu).
# If a kernel update dropped the module, rebuild it from the kept source, then load it.
# Installed by install_nano.sh as /usr/local/sbin/hikari-wifi-check (run by wifi-driver-check.service).
SRC="${1:-/home/ziad/rtl8851bu}"
KVER="$(uname -r)"
if modinfo 8851bu >/dev/null 2>&1; then
  modprobe 8851bu || true
  exit 0
fi
echo "8851bu missing for kernel $KVER: rebuilding from $SRC"
[ -f "$SRC/Makefile" ] || { echo "no driver source at $SRC (git clone it there again)"; exit 1; }
[ -d "/lib/modules/$KVER/build" ] || { echo "no kernel headers for $KVER (sudo apt install nvidia-l4t-kernel-headers)"; exit 1; }
make -C "$SRC" clean >/dev/null 2>&1 || true
make -C "$SRC" ARCH=arm64 -j"$(nproc)" && make -C "$SRC" ARCH=arm64 install && depmod -a && modprobe 8851bu \
  && echo "8851bu rebuilt and loaded" || { echo "8851bu rebuild failed"; exit 1; }
