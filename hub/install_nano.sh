#!/usr/bin/env bash
# Jarvis room hub on a Jetson Nano (JetPack 4 / Ubuntu 18.04) or a Pi.
# One command on the Nano:
#   curl -fsSL https://raw.githubusercontent.com/yadgv/Jarvis/main/hub/install_nano.sh | bash
# Run it again any time to update.
set -euo pipefail
DIR="$HOME/Jarvis"
VENV="$HOME/.jarvis-hub/venv"

echo "== 1/5 System packages (asks for your password)"
sudo apt-get update -qq
sudo apt-get install -y -qq git alsa-utils espeak-ng python3.8 python3.8-venv python3.8-dev
sudo usermod -aG audio "$USER" || true

echo "== 2/5 Jarvis code"
if [ -d "$DIR/.git" ]; then git -C "$DIR" pull -q --ff-only; else git clone -q https://github.com/yadgv/Jarvis.git "$DIR"; fi

echo "== 3/5 Python packages (a few minutes)"
mkdir -p "$HOME/.jarvis-hub"
[ -x "$VENV/bin/python" ] || python3.8 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/pip" install -q "numpy<1.25" requests tqdm "onnxruntime==1.16.3" "scipy<1.11" "scikit-learn<1.4"
"$VENV/bin/pip" install -q --no-deps openwakeword==0.6.0
"$VENV/bin/python" -c "import openwakeword.utils as u; u.download_models(['hey_jarvis'])"
# Small local Whisper so it can still hear you with no internet (optional).
"$VENV/bin/pip" install -q "faster-whisper==1.1.0" "ctranslate2==4.5.0" \
  || echo "   (local speech-to-text didn't install: it needs the internet to hear you)"

echo "== 4/5 Speaker check"
CARD=$(grep -iE 'emeet|usb' /proc/asound/cards | head -1 | sed -E 's/^ *[0-9]+ \[([^ ]+) *\].*/\1/' || true)
echo "   Sound card: ${CARD:-none found, using default}"
"$VENV/bin/python" "$DIR/hub/nano_hub.py" --say "Hello sir. The room hub is installed." || true

echo "== 5/5 Start on boot"
sed -e "s|__USER__|$USER|g" -e "s|__DIR__|$DIR|g" -e "s|__VENV__|$VENV|g" \
  "$DIR/hub/jarvis-hub.service" | sudo tee /etc/systemd/system/jarvis-hub.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable -q jarvis-hub
sudo systemctl restart jarvis-hub
echo
echo "Done. Say \"Hey Jarvis\"."
echo "Live log:  journalctl -u jarvis-hub -f"
