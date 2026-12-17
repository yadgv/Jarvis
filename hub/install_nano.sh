#!/usr/bin/env bash
# Hikari room hub on a Jetson Nano (JetPack 4 / Ubuntu 18.04) or a Pi.
# One command on the Nano:
#   wget -qO- https://raw.githubusercontent.com/yadgv/Jarvis/main/hub/install_nano.sh | bash
# Run it again any time to update.
set -euo pipefail
DIR="$HOME/Jarvis"
VENV="$HOME/.jarvis-hub/venv"

echo "== 1/5 System packages (asks for your password)"
sudo apt-get update -qq || echo "   (apt update had errors, going on)"
# Never `apt upgrade` the Nano (here or anywhere): a new kernel breaks the out-of-tree RTL8851BU
# Wi-Fi driver. --no-upgrade installs what's missing and leaves installed packages alone.
sudo apt-get install -y -qq --no-upgrade git alsa-utils pulseaudio-utils libasound2-plugins espeak-ng mpv i2c-tools python3.8 python3.8-venv python3.8-dev \
  || echo "   (apt had errors, often the Nano bootloader package; see Jetson Nano note in the vault. Going on)"
# The projector window on the hub's HDMI screen (hub/hub_projector.py) needs tkinter for Python 3.8.
sudo apt-get install -y -qq --no-upgrade python3.8-tk \
  || echo "   (no python3.8-tk: the projector can't open a window on the hub)"
sudo usermod -aG audio "$USER" || true
sudo usermod -aG video "$USER" || true  # the webcam (camera.py)
# Webcam: never let USB autosuspend put it to sleep (it came back only after a replug), and let the
# video group reset its USB port (camera.py usb_reset = unplug/replug in software).
printf '%s\n' \
  'ACTION=="add", SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="046d", ATTR{power/control}="on", MODE="0664", GROUP="video"' \
  'ACTION=="add", SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ENV{ID_USB_INTERFACES}=="*:0e*", ATTR{power/control}="on", MODE="0664", GROUP="video"' \
  | sudo tee /etc/udev/rules.d/71-hikari-webcam.rules >/dev/null
sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=usb || true
sudo usermod -aG i2c "$USER" 2>/dev/null || true  # the little OLED screen (hub/oled.py)
sudo usermod -aG dialout,gpio "$USER" 2>/dev/null || sudo usermod -aG dialout "$USER" || true  # desk sensor (hub/presence.py)
sudo systemctl disable --now nvgetty 2>/dev/null || true  # frees the UART on pins 8/10 for the sensor

echo "== 2/5 Hikari code"
if [ -d "$DIR/.git" ]; then git -C "$DIR" checkout -q main; else git clone -q https://github.com/yadgv/Jarvis.git "$DIR"; fi
# Stand on the newest release (tested), not whatever is on main. After this the hub
# updates itself every night at 3 and when you say "update yourself" (updater.py).
git -C "$DIR" fetch -q --tags origin
TAG=$(git -C "$DIR" describe --tags --abbrev=0 --match 'v*' origin/main 2>/dev/null || true)
if [ -n "$TAG" ]; then git -C "$DIR" merge -q --ff-only "$TAG" 2>/dev/null || true; echo "   release $TAG"; else git -C "$DIR" merge -q --ff-only origin/main || true; fi

echo "== 3/5 Python packages (a few minutes)"
mkdir -p "$HOME/.jarvis-hub"
[ -x "$VENV/bin/python" ] || python3.8 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/pip" install -q "numpy<1.25" "requests<3" "tqdm<5" "onnxruntime==1.16.3" "scipy<1.11" "scikit-learn<1.4"
"$VENV/bin/pip" install -q --no-deps openwakeword==0.6.0
"$VENV/bin/pip" install -q "icalendar<6" "recurring-ical-events<3"  # his calendar while the PC is off
"$VENV/bin/pip" install -q --prefer-binary "Pillow<11" smbus2 || echo "   (OLED screen packages didn't install)"
"$VENV/bin/pip" install -q "pyserial<4" || echo "   (pyserial didn't install: no desk sensor)"
"$VENV/bin/pip" install -q --prefer-binary "opencv-python-headless<4.9" || echo "   (OpenCV didn't install: no webcam)"
"$VENV/bin/pip" install -q --prefer-binary --only-binary cryptography "cryptography<44" "pywebpush<2.2" \
  || echo "   (pywebpush didn't install: no app push notifications; Telegram still works)"
"$VENV/bin/python" -c "import openwakeword.utils as u; u.download_models(['hey_jarvis'])"
# Backup voice: Piper (natural, offline) for when Fish Audio is down; espeak-ng stays the last resort.
P="$HOME/.jarvis-hub/piper"
if [ "$(uname -m)" = aarch64 ] && [ ! -x "$P/piper/piper" ]; then
  mkdir -p "$P" && wget -qO- https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_linux_aarch64.tar.gz | tar xz -C "$P" \
    && wget -qO "$P/voice.onnx" https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_GB/alan/medium/en_GB-alan-medium.onnx \
    && wget -qO "$P/voice.onnx.json" https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_GB/alan/medium/en_GB-alan-medium.onnx.json
fi
if [ "$(echo "Testing, sir." | "$P/piper/piper" --model "$P/voice.onnx" --output_raw 2>/dev/null | wc -c)" -gt 1000 ]; then
  echo "   backup voice (Piper) OK"
else
  rm -rf "$P"; echo "   (Piper doesn't run here: espeak-ng is the backup voice)"
fi

# Music: yt-dlp finds songs on YouTube, mpv plays them (hub/room_music.py).
mkdir -p "$HOME/.jarvis-hub/bin"
case "$(uname -m)" in aarch64) YTB=yt-dlp_linux_aarch64 ;; x86_64) YTB=yt-dlp_linux ;; *) YTB=yt-dlp ;; esac
if wget -qO "$HOME/.jarvis-hub/bin/yt-dlp.new" "https://github.com/yt-dlp/yt-dlp/releases/latest/download/$YTB" \
   && chmod +x "$HOME/.jarvis-hub/bin/yt-dlp.new" && "$HOME/.jarvis-hub/bin/yt-dlp.new" --version >/dev/null 2>&1; then
  mv "$HOME/.jarvis-hub/bin/yt-dlp.new" "$HOME/.jarvis-hub/bin/yt-dlp"; echo "   music (yt-dlp) OK"
else
  rm -f "$HOME/.jarvis-hub/bin/yt-dlp.new"; "$VENV/bin/pip" install -q --upgrade yt-dlp || echo "   (yt-dlp didn't install: music won't work)"
fi
# Local Whisper so it can still hear you when the free cloud ones rest or there's no internet (optional).
# Python 3.8 (JetPack 4): try the newest pins first, then older ones that still ship py3.8 aarch64 wheels.
if ! "$VENV/bin/python" -c "import faster_whisper" 2>/dev/null; then
  "$VENV/bin/pip" install --prefer-binary "av==12.3.0" "tokenizers==0.20.3" "ctranslate2==4.5.0" \
    "huggingface_hub<0.32" "faster-whisper==1.1.0" 2>&1 | tail -3 || true
fi
if ! "$VENV/bin/python" -c "import faster_whisper" 2>/dev/null; then
  "$VENV/bin/pip" install --prefer-binary "av==11.0.0" "tokenizers==0.19.1" "ctranslate2==4.4.0" \
    "huggingface_hub<0.25" "faster-whisper==1.0.3" 2>&1 | tail -3 || true
fi
# base.en for requests (better than tiny.en, ~150 MB), tiny.en for quick name checks. Downloaded now, not mid-sentence.
"$VENV/bin/python" -c "from faster_whisper import WhisperModel; WhisperModel('tiny.en', device='cpu', compute_type='int8'); WhisperModel('base.en', device='cpu', compute_type='int8')" \
  && echo "   local speech-to-text OK (base.en + tiny.en)" || echo "   (local speech-to-text didn't install: paste the lines above to Claude)"

if ! grep -qs GROQ_API_KEY "$HOME/.jarvis-hub/keys.env" "$HOME/.jarvis-hub/hub.json"; then
  echo "   The hub hears you with Groq's free Whisper. It gets the key from the PC when they pair,"
  read -rp "   or paste your Groq key now (gsk_..., Enter to skip): " KEY </dev/tty || KEY=""
  [ -n "$KEY" ] && echo "GROQ_API_KEY=$KEY" > "$HOME/.jarvis-hub/keys.env" && chmod 600 "$HOME/.jarvis-hub/keys.env"
fi

echo "== 4/5 Speaker check"
CARD=$(grep -iE 'emeet|usb' /proc/asound/cards | head -1 | sed -E 's/^ *[0-9]+ \[([^ ]+) *\].*/\1/' || true)
echo "   Sound card: ${CARD:-none found, using default}"
"$VENV/bin/python" "$DIR/hub/nano_hub.py" --say "Hello sir. The room hub is installed." || true

echo "== 5/5 Start on boot"
# Start his PulseAudio at boot even before anyone logs in (the hub talks through it).
sudo loginctl enable-linger "$USER" || true
systemctl --user enable pulseaudio.socket pulseaudio.service >/dev/null 2>&1 || true
sed -e "s|__USER__|$USER|g" -e "s|__DIR__|$DIR|g" -e "s|__VENV__|$VENV|g" -e "s|__UID__|$(id -u)|g" \
  "$DIR/hub/jarvis-hub.service" | sudo tee /etc/systemd/system/jarvis-hub.service >/dev/null
# Hardware watchdog: if the whole Nano freezes (kernel, Wi-Fi driver), the Tegra watchdog reboots it.
if [ -e /dev/watchdog ] && [ ! -f /etc/systemd/system.conf.d/hikari-watchdog.conf ]; then
  sudo mkdir -p /etc/systemd/system.conf.d
  printf '[Manager]\nRuntimeWatchdogSec=30\n' | sudo tee /etc/systemd/system.conf.d/hikari-watchdog.conf >/dev/null
  sudo systemctl daemon-reexec
fi
# Wi-Fi driver: hold the kernel so apt can't swap it silently, and rebuild 8851bu at boot if it ever vanishes.
HOLD=$(dpkg-query -W -f='${Package}\n' 'nvidia-l4t-kernel*' nvidia-l4t-bootloader 2>/dev/null || true)
[ -n "$HOLD" ] && echo "$HOLD" | xargs sudo apt-mark hold >/dev/null && echo "   kernel packages held"
WIFI_SRC="$HOME/rtl8851bu"
if [ -f "$WIFI_SRC/Makefile" ]; then
  sudo install -m 755 "$DIR/hub/wifi_driver_check.sh" /usr/local/sbin/hikari-wifi-check
  sed "s|__SRC__|$WIFI_SRC|" "$DIR/hub/wifi-driver-check.service" | sudo tee /etc/systemd/system/wifi-driver-check.service >/dev/null
  sudo systemctl daemon-reload
  sudo systemctl enable -q wifi-driver-check
  echo "   Wi-Fi driver boot check on (keep $WIFI_SRC)"
else
  echo "   (no $WIFI_SRC: Wi-Fi driver boot check skipped)"
fi
# 2 GB of RAM runs out with Whisper + camera + GPU vision: add a 4 GB swap file (zram alone isn't enough).
# Only when there's room (8 GB free) and less than 3 GB of swap. HUB_SWAP=0 in keys.env skips it.
SWAP_MB=$(awk '/SwapTotal/ {print int($2/1024)}' /proc/meminfo)
FREE_GB=$(df -BG --output=avail / | tail -1 | tr -dc 0-9)
if ! grep -qs '^HUB_SWAP=0' "$HOME/.jarvis-hub/keys.env" && [ "${SWAP_MB:-0}" -lt 3000 ] && [ "${FREE_GB:-0}" -ge 8 ] \
   && [ ! -f /swapfile-hikari ]; then
  sudo fallocate -l 4G /swapfile-hikari && sudo chmod 600 /swapfile-hikari && sudo mkswap /swapfile-hikari >/dev/null \
    && sudo swapon -p 1 /swapfile-hikari \
    && (grep -qs swapfile-hikari /etc/fstab || echo '/swapfile-hikari none swap sw,pri=1 0 0' | sudo tee -a /etc/fstab >/dev/null) \
    && echo "   4 GB swap file on (zram stays first)" || echo "   (swap file failed; fine)"
fi
# The projector is this board's HDMI screen: never blank it or lock the desktop after a while idle.
# HUB_SCREEN_BLANK=1 in keys.env skips this (and the AI Nano of a split hub has no projector).
if ! grep -qsiE '^HUB_(ROLE=ai|SCREEN_BLANK=1)' "$HOME/.jarvis-hub/keys.env"; then
  sudo mkdir -p /etc/X11/xorg.conf.d
  printf '%s\n' 'Section "ServerFlags"' '  Option "BlankTime" "0"' '  Option "StandbyTime" "0"' \
    '  Option "SuspendTime" "0"' '  Option "OffTime" "0"' 'EndSection' 'Section "Extensions"' \
    '  Option "DPMS" "Disable"' 'EndSection' | sudo tee /etc/X11/xorg.conf.d/10-hikari-noblank.conf >/dev/null
  mkdir -p "$HOME/.config/autostart"
  printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Hikari screen awake' 'X-GNOME-Autostart-enabled=true' \
    "Exec=sh -c 'xset s off; xset s noblank; xset -dpms; gsettings set org.gnome.desktop.session idle-delay 0; gsettings set org.gnome.desktop.screensaver lock-enabled false; gsettings set org.gnome.desktop.screensaver idle-activation-enabled false; gsettings set org.gnome.settings-daemon.plugins.power idle-dim false'" \
    > "$HOME/.config/autostart/hikari-screen-awake.desktop"
  BUS="unix:path=/run/user/$(id -u)/bus"
  for kv in "org.gnome.desktop.session idle-delay 0" "org.gnome.desktop.screensaver lock-enabled false" \
            "org.gnome.desktop.screensaver idle-activation-enabled false" \
            "org.gnome.settings-daemon.plugins.power idle-dim false" \
            "org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type 'nothing'"; do
    eval "DBUS_SESSION_BUS_ADDRESS=$BUS gsettings set $kv" 2>/dev/null || true
  done
  (DISPLAY=:0 xset s off && DISPLAY=:0 xset s noblank && DISPLAY=:0 xset -dpms) 2>/dev/null \
    && echo "   projector screen: blanking off" || echo "   projector screen: blanking off from next login"
fi
sudo systemctl daemon-reload
sudo systemctl enable -q jarvis-hub
sudo systemctl restart jarvis-hub
echo "== GPU vision for the camera (Jetson only; long the first time)"
if [ -f /etc/nv_tegra_release ] && ! grep -qs '^HUB_MAX_PERF=0' "$HOME/.jarvis-hub/keys.env"; then
  sudo cp "$DIR/hub/hikari-perf.service" /etc/systemd/system/hikari-perf.service
  sudo systemctl daemon-reload && sudo systemctl enable -q hikari-perf && sudo systemctl restart hikari-perf \
    && echo "   max performance on (MAXN + jetson_clocks; HUB_MAX_PERF=0 in keys.env turns it off)"
elif [ -f /etc/systemd/system/hikari-perf.service ]; then
  sudo systemctl disable -q --now hikari-perf 2>/dev/null || true
  echo "   max performance off (HUB_MAX_PERF=0)"
fi
if grep -qsi '^HUB_ROLE=ai' "$HOME/.jarvis-hub/keys.env"; then  # split hub: the camera is on the other Nano
  sudo systemctl disable -q --now hikari-vision 2>/dev/null || true
  echo "   skipped: HUB_ROLE=ai (no camera here; saves the RAM for the helper's brain)"
else
  export DIR; bash "$DIR/hub/install_gpu_vision.sh" || echo "   (GPU vision skipped: the camera uses OpenCV)"
fi
echo "   GPU vision status: $(cat "$HOME/.jarvis-hub/gpu_vision_status" 2>/dev/null || echo unknown)"
echo "   (check any time: cat ~/.jarvis-hub/gpu_vision_status; build log: tail -f ~/.jarvis-hub/gpu-vision-install.log)"
echo
echo "Done. Say \"Hey Hikari\"."
echo "Live log:  journalctl -u jarvis-hub -f"
