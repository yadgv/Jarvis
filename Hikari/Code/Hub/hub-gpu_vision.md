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

Unix socket `~/.jarvis-hub/vision.sock` (0600): JSON header line {w,h,hands} + BGR bytes -> JSON {people, hands, ms}, keypoints 0..1. Models: poseNet resnet18-body always, resnet18-hand only while hand control is on (unloaded after 2 min idle, RAM).

Client: `camera.GpuVision` ([[camera]]); `Eye(gpu=...)` uses it for heads/people/hand when live, OpenCV otherwise. Expected (not measured): body ~15-20 fps alone, ~8-10 with hand; helper ~400-600 MB RAM.
