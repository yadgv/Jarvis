#!/usr/bin/env bash
# GPU vision for the hub camera: NVIDIA jetson-inference (TensorRT poseNet) on a Jetson Nano, JetPack 4.
# install_nano.sh runs this. The first time it builds jetson-inference from source in the BACKGROUND
# (systemd unit hikari-vision-build, 45-90 min); install_nano.sh finishes right away and the hub keeps working.
#   progress:  tail -f ~/.jarvis-hub/gpu-vision-install.log
#   status:    cat ~/.jarvis-hub/gpu_vision_status   (the camera page shows it too)
# Skip it with HUB_GPU_VISION=0 (env or ~/.jarvis-hub/keys.env); the hub then keeps using OpenCV.
set -uo pipefail

if [ "${1:-}" = "--build" ]; then  # the background part, run as root by systemd-run
  U="$2"; DIR="$3"; H=$(getent passwd "$U" | cut -d: -f6)
  SRC="$H/jetson-inference"; LOG="$H/.jarvis-hub/gpu-vision-install.log"; ST="$H/.jarvis-hub/gpu_vision_status"
  say() { echo "$(date '+%H:%M') $*" >>"$LOG"; }
  status() { echo "$*" >"$ST"; chown "$U" "$ST" "$LOG" 2>/dev/null; say "STATUS: $*"; }
  fail() { status "failed: $* (log: ~/.jarvis-hub/gpu-vision-install.log)"; exit 1; }
  export DEBIAN_FRONTEND=noninteractive
  apt-get install -y -qq --no-upgrade python3-dev libpython3-dev python3-numpy >>"$LOG" 2>&1 || say "apt had errors"
  if ! /usr/bin/python3 -c "import jetson.inference" 2>/dev/null; then
    status "building: cmake (started $(date '+%H:%M'))"
    { mkdir -p "$SRC/build" && cd "$SRC/build"; } || fail "no source folder $SRC"
    # Python 3.6 bindings only (the helper's Python). On JetPack 4 the 2.7 ones fail to link (-lnpymath) and
    # the 3.8 ones need a NumPy the system doesn't have. Their CMake list is a plain set(), so patch it.
    for f in "$SRC/python/CMakeLists.txt" "$SRC/utils/python/CMakeLists.txt"; do
      [ -f "$f" ] && sed -i -E 's/set\(PYTHON_BINDING_VERSIONS 2\.7[^)]*\)/set(PYTHON_BINDING_VERSIONS 3.6)/' "$f"
    done
    rm -rf "$SRC/build/python/bindings_python_2.7" "$SRC/build/utils/python/bindings_python_2.7"
    # jetson-utils links NumPy's libnpymath.a by name with its own -L, but the jetson-inference module that
    # links on top of it gets no -L ("cannot find -lnpymath"). Find the lib and hand its folder to the linker.
    NPY=$(/usr/bin/python3 -c "import numpy, os; print(os.path.join(os.path.dirname(numpy.__file__), 'core', 'lib'))" 2>/dev/null)
    [ -f "$NPY/libnpymath.a" ] || NPY=$(dirname "$(find /usr/lib/python3* /usr/local/lib/python3* -name libnpymath.a 2>/dev/null | head -1)" 2>/dev/null)
    if [ -n "$NPY" ] && [ -f "$NPY/libnpymath.a" ]; then
      say "NumPy math lib: $NPY"; export LIBRARY_PATH="$NPY${LIBRARY_PATH:+:$LIBRARY_PATH}"
      LDF="-L$NPY"
    else
      say "warning: libnpymath.a not found"; LDF=""
    fi
    cmake -DBUILD_INTERACTIVE=NO -DCMAKE_SHARED_LINKER_FLAGS="$LDF" ../ >>"$LOG" 2>&1 || fail "cmake (configure) step"
    grep -q "Python versions:  3.6$" "$LOG" || say "warning: check which Python bindings cmake chose (above)"
    status "building: compiling, about 45-90 min (started $(date '+%H:%M'))"
    make -j2 >>"$LOG" 2>&1 || { say "make -j2 failed, retrying with 1 job (less memory)"; make -j1 >>"$LOG" 2>&1; } \
      || fail "compile step"
    status "building: installing"
    make install >>"$LOG" 2>&1 || fail "make install step"
    ldconfig
    /usr/bin/python3 -c "import jetson.inference" >>"$LOG" 2>&1 || fail "built, but Python 3 can't import jetson.inference"
  fi
  status "building: downloading the body and hand models"
  # Download both pose models and build their TensorRT engines now (a few minutes), not on first use.
  /usr/bin/python3 -c "import jetson.inference as j; j.poseNet('resnet18-body'); j.poseNet('resnet18-hand')" \
    >>"$LOG" 2>&1 || fail "model download / TensorRT engine step"
  sed -e "s|__USER__|$U|g" -e "s|__DIR__|$DIR|g" "$DIR/hub/hikari-vision.service" >/etc/systemd/system/hikari-vision.service
  { systemctl daemon-reload && systemctl enable -q hikari-vision && systemctl restart hikari-vision; } || fail "service start"
  status "ready"
  exit 0
fi

DIR="${DIR:-$HOME/Jarvis}"
SRC="$HOME/jetson-inference"
KEYS="$HOME/.jarvis-hub/keys.env"
LOG="$HOME/.jarvis-hub/gpu-vision-install.log"
ST="$HOME/.jarvis-hub/gpu_vision_status"
mkdir -p "$HOME/.jarvis-hub"
if [ "${HUB_GPU_VISION:-}" = 0 ] || grep -qs '^HUB_GPU_VISION=0' "$KEYS"; then
  echo "off (HUB_GPU_VISION=0)" >"$ST"; echo "   GPU vision: off (HUB_GPU_VISION=0)"; exit 0
fi
if [ ! -f /etc/nv_tegra_release ]; then
  echo "not installed: not a Jetson" >"$ST"; echo "   GPU vision: not a Jetson, OpenCV only"; exit 0
fi
if systemctl is-active -q hikari-vision-build 2>/dev/null; then
  echo "   GPU vision: still building ($(cat "$ST" 2>/dev/null)). Progress: tail -f $LOG"; exit 0
fi
if /usr/bin/python3 -c "import jetson.inference" 2>/dev/null && systemctl is-active -q hikari-vision 2>/dev/null; then
  sudo systemctl restart hikari-vision
  echo "ready" >"$ST"; echo "   GPU vision: ready (journalctl -u hikari-vision -n 20)"; exit 0
fi

echo "$(date '+%H:%M') install_gpu_vision.sh starting" >"$LOG"
echo "   GPU vision: getting the parts (log: $LOG)"
# shellcheck disable=SC2024  # (the log is his file on purpose)
sudo apt-get install -y -qq --no-upgrade git cmake python3-dev libpython3-dev python3-numpy >>"$LOG" 2>&1 \
  || echo "   (apt had errors; going on)"
# A 2 GB Nano runs out of memory compiling: make sure there's 4 GB of swap.
SWAP_MB=$(free -m | awk '/^Swap:/ {print $2}')
if [ "${SWAP_MB:-0}" -lt 3500 ] && [ ! -f /swapfile ]; then
  sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile \
    && echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null && echo "   added 4 GB swap"
fi
if ! /usr/bin/python3 -c "import jetson.inference" 2>/dev/null; then
  # NVIDIA's documented clone (full submodules: a shallow submodule can't reach its pinned commit).
  if [ ! -f "$SRC/CMakeLists.txt" ]; then
    rm -rf "$SRC"
    git clone --recursive --depth=1 https://github.com/dusty-nv/jetson-inference "$SRC" >>"$LOG" 2>&1 \
      || { echo "failed: couldn't download jetson-inference (log: ~/.jarvis-hub/gpu-vision-install.log)" >"$ST";
           echo "   GPU vision FAILED: couldn't download jetson-inference. See $LOG"; exit 0; }
  fi
  git -C "$SRC" submodule update --init --recursive >>"$LOG" 2>&1 || true
fi
echo "building: queued" >"$ST"
sudo systemctl reset-failed hikari-vision-build 2>/dev/null || true
# shellcheck disable=SC2024
if sudo systemd-run --unit=hikari-vision-build --collect --nice=5 /bin/bash "$DIR/hub/install_gpu_vision.sh" --build "$USER" "$DIR" \
     >>"$LOG" 2>&1; then
  echo "   GPU vision: building in the background (45-90 min the first time). The hub uses OpenCV until it's ready."
  echo "   Watch it:  tail -f $LOG"
else
  echo "failed: couldn't start the background build (log: ~/.jarvis-hub/gpu-vision-install.log)" >"$ST"
  echo "   GPU vision FAILED to start the build. See $LOG"
fi
