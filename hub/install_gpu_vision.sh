#!/usr/bin/env bash
# GPU vision for the hub camera: NVIDIA jetson-inference (TensorRT poseNet) on a Jetson Nano, JetPack 4.
# install_nano.sh runs this. First time: builds from source, about 45-90 minutes on a Nano (later runs: seconds).
# Skip it with HUB_GPU_VISION=0 (env or ~/.jarvis-hub/keys.env); the hub then keeps using OpenCV.
set -uo pipefail
DIR="${DIR:-$HOME/Jarvis}"
SRC="$HOME/jetson-inference"
KEYS="$HOME/.jarvis-hub/keys.env"
if [ "${HUB_GPU_VISION:-}" = 0 ] || grep -qs '^HUB_GPU_VISION=0' "$KEYS"; then
  echo "   (GPU vision off: HUB_GPU_VISION=0)"; exit 0
fi
if [ ! -f /etc/nv_tegra_release ]; then echo "   (not a Jetson: no GPU vision, OpenCV only)"; exit 0; fi

if ! /usr/bin/python3 -c "import jetson.inference" 2>/dev/null; then
  echo "   building jetson-inference (45-90 min the first time; the hub keeps working meanwhile)"
  sudo apt-get install -y -qq --no-upgrade git cmake libpython3-dev python3-numpy || true
  # A 2 GB Nano runs out of memory compiling: make sure there's 4 GB of swap.
  SWAP_MB=$(free -m | awk '/^Swap:/ {print $2}')
  if [ "${SWAP_MB:-0}" -lt 3500 ] && [ ! -f /swapfile ]; then
    sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile \
      && echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null && echo "   added 4 GB swap"
  fi
  [ -d "$SRC/.git" ] || git clone -q --depth=1 --recurse-submodules --shallow-submodules \
    https://github.com/dusty-nv/jetson-inference "$SRC" || { echo "   (couldn't download jetson-inference)"; exit 0; }
  mkdir -p "$SRC/build" && cd "$SRC/build" || exit 0
  if cmake -DBUILD_INTERACTIVE=NO ../ >/tmp/jetson-inference-build.log 2>&1 \
     && make -j2 >>/tmp/jetson-inference-build.log 2>&1 && sudo make install 2>&1 | tee -a /tmp/jetson-inference-build.log >/dev/null; then
    sudo ldconfig
  else
    echo "   (jetson-inference build failed: see /tmp/jetson-inference-build.log; the hub keeps using OpenCV)"; exit 0
  fi
fi
# Download the two pose models and build their TensorRT engines now (a few minutes), not on first use.
echo "   preparing the body and hand models"
/usr/bin/python3 -c "import jetson.inference as j; j.poseNet('resnet18-body'); j.poseNet('resnet18-hand')" \
  >/tmp/hikari-vision-models.log 2>&1 || echo "   (model download failed: see /tmp/hikari-vision-models.log)"
sed -e "s|__USER__|$USER|g" -e "s|__DIR__|$DIR|g" "$DIR/hub/hikari-vision.service" \
  | sudo tee /etc/systemd/system/hikari-vision.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable -q hikari-vision
sudo systemctl restart hikari-vision
echo "   GPU vision on (log: journalctl -u hikari-vision -n 20)"
