"""GPU vision helper for the hub camera (Jetson Nano, JetPack 4).

Runs as its own service (hikari-vision) with the Nano's system Python 3.6, because NVIDIA's
jetson-inference (TensorRT) has bindings for that Python only; the hub (Python 3.8) sends it frames over a
local socket (camera.GpuVision) and gets back skeletons:
  body: poseNet resnet18-body (people, head, shoulders, wrists) ~15-20 fps on the Nano's GPU
  hand: poseNet resnet18-hand (21 points per hand), loaded only while hand control is on
Protocol: one JSON line {"w","h","hands"} + w*h*3 BGR bytes -> one JSON line
  {"people": [{"kp": {name: [x, y]}}], "hands": [{"kp": {...}}], "ms": n}, coordinates 0..1.
Python 3.6: no f-strings with '=', no dataclasses, no walrus.
"""
import json
import os
import socket
import sys
import time

SOCK = os.path.expanduser(os.getenv("HUB_VISION_SOCK") or "~/.jarvis-hub/vision.sock")
HAND_IDLE = 120  # unload the hand model after 2 min without a hand request (RAM on a 2 GB Nano)


STATUS = os.path.expanduser("~/.jarvis-hub/gpu_vision_status")  # shown on the camera page


def status(text):
    try:
        with open(STATUS, "w") as f:
            f.write(text + "\n")
    except OSError:
        pass


def log(text):
    print("vision: " + text, flush=True)


class Models:
    def __init__(self):
        import jetson.inference as ji
        import jetson.utils as ju
        self.ji, self.ju = ji, ju
        self.body = ji.poseNet("resnet18-body", threshold=0.15)
        self.hand = None
        self.hand_at = 0.0
        log("body model ready")

    def _hand(self):
        self.hand_at = time.time()
        if self.hand is None:
            self.hand = self.ji.poseNet("resnet18-hand", threshold=0.15)
            log("hand model ready")
        return self.hand

    def idle(self):
        if self.hand is not None and time.time() - self.hand_at > HAND_IDLE:
            self.hand = None
            log("hand model unloaded (hand control idle)")

    def run(self, net, img, w, h):
        out = []
        for pose in net.Process(img, overlay="none"):
            kp = {}
            for k in pose.Keypoints:
                kp[net.GetKeypointName(k.ID)] = [round(k.x / float(w), 4), round(k.y / float(h), 4)]
            if kp:
                out.append({"kp": kp})
        return out

    def look(self, frame, hands, rgb=False):
        h, w = frame.shape[:2]
        img = self.ju.cudaFromNumpy(frame if rgb else frame[:, :, ::-1].copy())  # (the hub sends RGB now)
        t = time.time()
        res = {"people": self.run(self.body, img, w, h), "hands": []}
        if hands:
            res["hands"] = self.run(self._hand(), img, w, h)
        res["ms"] = int((time.time() - t) * 1000)
        return res


def read_exact(conn, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(min(1 << 20, n - len(buf)))
        if not chunk:
            raise EOFError
        buf.extend(chunk)
    return buf  # (writable, so the frame needs no copy)


def read_line(conn):
    buf = bytearray()
    while not buf.endswith(b"\n"):
        c = conn.recv(1)
        if not c:
            raise EOFError
        buf.extend(c)
        if len(buf) > 4096:
            raise ValueError("header too long")
    return json.loads(buf.decode())


def serve(models):
    import numpy as np
    try:
        os.unlink(SOCK)
    except OSError:
        pass
    os.makedirs(os.path.dirname(SOCK), exist_ok=True)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(SOCK)
    os.chmod(SOCK, 0o600)  # only his user (the hub) can send frames
    srv.listen(2)
    srv.settimeout(30)
    log("listening on " + SOCK)
    while True:
        models.idle()
        try:
            conn, _ = srv.accept()
        except socket.timeout:
            continue
        conn.settimeout(60)  # the camera asks every ~10 s when idle: 10 s dropped every other look (Dec 18)
        try:
            while True:
                head = read_line(conn)
                w, h = int(head["w"]), int(head["h"])
                if not (0 < w <= 1920 and 0 < h <= 1080):
                    raise ValueError("bad size")
                frame = np.frombuffer(read_exact(conn, w * h * 3), np.uint8).reshape(h, w, 3)
                try:
                    res = models.look(frame, bool(head.get("hands")), bool(head.get("rgb")))
                except Exception as e:  # a bad frame: say so, keep serving
                    res = {"error": "{}: {}".format(type(e).__name__, e)}
                conn.sendall((json.dumps(res) + "\n").encode())
                models.idle()
        except (EOFError, socket.timeout, ConnectionError):
            pass
        except Exception as e:
            log("client dropped: {}: {}".format(type(e).__name__, e))
        finally:
            conn.close()


def main():
    try:
        models = Models()
    except Exception as e:  # no jetson-inference: the hub keeps using OpenCV; don't restart-loop fast
        log("can't load the GPU models ({}: {}); the hub uses OpenCV instead".format(type(e).__name__, e))
        status("failed: the helper can't load the pose models ({}: {}); see journalctl -u hikari-vision"
               .format(type(e).__name__, str(e)[:120]))
        time.sleep(600)
        return 1
    status("ready")
    serve(models)
    return 0


if __name__ == "__main__":
    sys.exit(main())
