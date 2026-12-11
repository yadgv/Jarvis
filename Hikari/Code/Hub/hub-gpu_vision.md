---
type: code
area: hub
path: hub/gpu_vision.py
summary: "GPU skeletons for the hub camera: NVIDIA poseNet body + hand on the Nano, own service, Python 3.6"
aliases: [gpu_vision.py]
tags: [code, hub]
updated: 2026-12-11
---
# hub/gpu_vision.py

Service `hikari-vision` (hub/hikari-vision.service), set up by `hub/install_gpu_vision.sh` (run by install_nano.sh; builds dusty-nv jetson-inference from source the first time, 45-90 min, adds 4 GB swap; `HUB_GPU_VISION=0` skips). Runs with system `/usr/bin/python3` (3.6, jetson-inference bindings), so keep it 3.6-compatible (test_gpu_helper_is_python_36).

Dec 11 fix (ziad: install was quick, page still said OpenCV): the build now runs in the background as root (`systemd-run` unit hikari-vision-build) so install_nano.sh finishes at once; plain `git clone --recursive --depth=1` (NVIDIA's documented clone; `--shallow-submodules` can't reach pinned submodule commits). Status in `~/.jarvis-hub/gpu_vision_status` (building: step / failed: step / ready), log `~/.jarvis-hub/gpu-vision-install.log`; `camera.gpu_status()` shows it on the camera page (Pose helper row) and in 'camera check'.

Build fix: on JetPack 4 jetson-inference also builds Python 2.7 bindings, which fail to link (`cannot find -lnpymath`). The build step patches both `python/CMakeLists.txt` (inference + utils) to `set(PYTHON_BINDING_VERSIONS 3.6)`. Then the 3.6 inference module failed the same way: jetson-utils' public link interface names `npymath` but its `-L` (link_directories) doesn't carry over. The build passes NumPy's `core/lib` as `-DCMAKE_SHARED_LINKER_FLAGS=-L...` and `LIBRARY_PATH`. Re-runs resume: clone and compiled objects are kept, models are downloaded once.

Speed (Dec 11, ziad 'as fast as possible'): GPU looks run in their own thread (`Eye.gpu_loop`, newest frame only) so capture/preview never wait; 320 px RGB frames; capture buffer 1 + 30 fps; preview 30 fps with GPU, JPEG reused for repeat asks; hand model only with a person in view; `hikari-perf.service` = nvpmodel MAXN + jetson_clocks (HUB_MAX_PERF=0 off). Camera page shows pose fps + pose delay. Container bench (fake 60 ms GPU): loop 14 -> 33 fps, pose 7 -> 14 fps; real Nano numbers unmeasured.

Unix socket `~/.jarvis-hub/vision.sock` (0600): JSON header line {w,h,hands} + BGR bytes -> JSON {people, hands, ms}, keypoints 0..1. Models: poseNet resnet18-body always, resnet18-hand only while hand control is on (unloaded after 2 min idle, RAM).

Client: `camera.GpuVision` ([[camera]]); `Eye(gpu=...)` uses it for heads/people/hand when live, OpenCV otherwise. Expected (not measured): body ~15-20 fps alone, ~8-10 with hand; helper ~400-600 MB RAM.
