#!/usr/bin/env bash
# Hikari's helper on the SECOND Jetson Nano (JetPack 4 / Ubuntu 18.04): a local brain (llama.cpp in
# Docker), local speech-to-text, and Telegram standby if the main room hub dies. See hub/HELPER.md.
# Needs internet first: an Ethernet cable to the main hub (run hub/link_helper.sh there) or to the router.
# One command on the second Nano:
#   wget -qO- https://raw.githubusercontent.com/yadgv/Jarvis/main/hub/install_helper.sh | bash
# Run it again any time to update. Env: HELPER_MODEL (default ggml-org/gemma-3-1b-it-GGUF:Q4_K_M).
set -euo pipefail
DIR="$HOME/Jarvis"
HD="$HOME/.jarvis-helper"
VENV="$HD/venv"
MODEL="${HELPER_MODEL:-ggml-org/gemma-3-1b-it-GGUF:Q4_K_M}"
IMAGE="ghcr.io/ggml-org/llama.cpp:server"

echo "== 1/5 System packages (asks for your password)"
sudo apt-get update -qq || echo "   (apt update had errors, going on)"
# Never `apt upgrade` a Nano: --no-upgrade installs what's missing and leaves the rest alone.
sudo apt-get install -y -qq --no-upgrade git python3.8 python3.8-venv python3.8-dev \
  || echo "   (apt had errors, often the Nano bootloader package; see the Jetson Nano note in the vault. Going on)"
command -v docker >/dev/null || sudo apt-get install -y -qq --no-upgrade docker.io || true
# Headless: the desktop takes ~400 MB of the 2 GB. Undo: sudo systemctl set-default graphical.target
if [ "$(systemctl get-default)" != multi-user.target ]; then
  sudo systemctl set-default multi-user.target >/dev/null && echo "   desktop off from the next boot (frees memory for the brain)"
fi

echo "== 2/5 Hikari code"
if [ -d "$DIR/.git" ]; then git -C "$DIR" checkout -q main; else git clone -q https://github.com/yadgv/Jarvis.git "$DIR"; fi
git -C "$DIR" fetch -q --tags origin
TAG=$(git -C "$DIR" describe --tags --abbrev=0 --match 'v*' origin/main 2>/dev/null || true)
if [ -n "$TAG" ]; then git -C "$DIR" merge -q --ff-only "$TAG" 2>/dev/null || true; echo "   release $TAG"; else git -C "$DIR" merge -q --ff-only origin/main || true; fi

echo "== 3/5 Speech-to-text (a few minutes)"
mkdir -p "$HD/models"
[ -x "$VENV/bin/python" ] || python3.8 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/pip" install -q "numpy<1.25" "requests<3"
if ! "$VENV/bin/python" -c "import faster_whisper" 2>/dev/null; then
  "$VENV/bin/pip" install --prefer-binary "av==12.3.0" "tokenizers==0.20.3" "ctranslate2==4.5.0" \
    "huggingface_hub<0.32" "faster-whisper==1.1.0" 2>&1 | tail -3 || true
fi
"$VENV/bin/python" -c "from faster_whisper import WhisperModel; WhisperModel('base.en', device='cpu', compute_type='int8')" \
  && echo "   speech-to-text OK" || echo "   (speech-to-text didn't install: the helper still does the brain and standby)"

echo "== 4/5 Local brain: $MODEL (downloads ~1 GB the first time)"
sudo docker rm -f hikari-llm >/dev/null 2>&1 || true
if sudo docker pull -q "$IMAGE" >/dev/null; then
  sudo docker run -d --name hikari-llm --restart unless-stopped --memory 1400m \
    -p 127.0.0.1:8080:8080 -v "$HD/models:/models" -e LLAMA_CACHE=/models \
    "$IMAGE" -hf "$MODEL" -c 2048 -t 4 --host 0.0.0.0 --port 8080 >/dev/null
  OK=""
  for _ in $(seq 120); do
    if "$VENV/bin/python" -c "import requests,sys; sys.exit(0 if requests.get('http://127.0.0.1:8080/health',timeout=2).ok else 1)" 2>/dev/null; then OK=1; break; fi
    if [ "$(sudo docker inspect -f '{{.State.Running}}' hikari-llm 2>/dev/null)" != true ]; then break; fi
    sleep 5
  done
  if [ -n "$OK" ]; then
    echo "   local brain OK"
  else
    echo "   (local brain didn't start; last lines of its log:)"; sudo docker logs --tail 8 hikari-llm 2>&1 || true
  fi
else
  echo "   (couldn't download the llama.cpp image: no local brain. Speech-to-text and standby still work)"
fi

echo "== 5/5 Start on boot"
sed -e "s|__USER__|$USER|g" -e "s|__DIR__|$DIR|g" -e "s|__VENV__|$VENV|g" \
  "$DIR/hub/jarvis-helper.service" | sudo tee /etc/systemd/system/jarvis-helper.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable -q jarvis-helper
sudo systemctl restart jarvis-helper
echo
echo "Done. The room hub finds this Nano by itself within a minute (ask it: \"is the helper on?\")."
echo "Live log:  journalctl -u jarvis-helper -f"
