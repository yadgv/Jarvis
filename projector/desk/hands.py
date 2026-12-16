"""Hands seen by the desk camera: one Hand per hand per frame, plus the finders that make them.

Finders (all return [Hand] with points normalized 0..1 in CAMERA space):
  MediaPipeHands  21 landmarks per hand (best). Needs `mediapipe`; downloads hand_landmarker.task
                  (7.8 MB, Google) into memory/ the first time.
  ContourHands    OpenCV fallback: skin colour + contour. Fingertip, palm and finger count only,
                  so no pinch (tap/fist/open palm/hover still work).
  best_finder()   MediaPipe if it loads, else OpenCV, else None.
Smoothing: OneEuro (low lag when moving fast, steady when still). Ids: Tracks keeps a hand's id while
it moves, so pinch/drag follow the same hand frame to frame.
"""
import math
import os
import time

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/"
             "float16/latest/hand_landmarker.task")
INSTALL_HINT = ('python3.13 -m pip install --no-deps "mediapipe<2" && '
                'python3.13 -m pip install absl-py "flatbuffers<26" certifi matplotlib')

WRIST, THUMB_TIP, THUMB_IP, INDEX_PIP, INDEX_TIP = 0, 4, 3, 6, 8
_FINGERS = ((8, 6), (12, 10), (16, 14), (20, 18))  # (tip, pip) index..pinky
_PALM = (0, 5, 9, 13, 17)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


class Hand:
    """One hand in one frame. lm = 21 (x, y) landmarks or None (OpenCV fallback).
    tip = index fingertip, thumb = thumb tip (None = unknown), palm = palm centre,
    size = wrist to middle knuckle, fingers = how many are up (0 fist .. 5 open; None = unknown)."""

    def __init__(self, tip, palm, size, fingers=None, thumb=None, lm=None, side="", score=1.0, hid=None):
        self.tip, self.palm, self.size, self.fingers = tuple(tip), tuple(palm), float(size), fingers
        self.thumb = tuple(thumb) if thumb is not None else None
        self.lm, self.side, self.score, self.id = lm, side, score, hid

    @classmethod
    def from_landmarks(cls, lm, side="", score=1.0):
        lm = [(float(p[0]), float(p[1])) for p in lm]
        palm = (sum(lm[i][0] for i in _PALM) / 5.0, sum(lm[i][1] for i in _PALM) / 5.0)
        size = max(dist(lm[0], lm[9]), 1e-4)
        return cls(lm[INDEX_TIP], palm, size, count_fingers(lm), lm[THUMB_TIP], lm, side, score)

    @property
    def pinch(self):
        """Thumb tip to index tip, in hand sizes (None if the thumb isn't known)."""
        if self.thumb is None:
            return None
        return dist(self.thumb, self.tip) / self.size

    @property
    def index_out(self):
        """Index finger reaching out past its knuckle (a pinch, not a fist with the thumb on top)."""
        if self.lm is None:
            return True
        w = self.lm[WRIST]
        return dist(self.lm[INDEX_TIP], w) > dist(self.lm[5], w) * 1.15

    @property
    def pinch_point(self):
        if self.thumb is None:
            return self.tip
        return ((self.thumb[0] + self.tip[0]) / 2.0, (self.thumb[1] + self.tip[1]) / 2.0)

    def mapped(self, fn):
        """The same hand with every point passed through fn((x, y)) -> (x, y) (camera -> projector)."""
        tip, palm = fn(self.tip), fn(self.palm)
        thumb = fn(self.thumb) if self.thumb is not None else None
        # size in the new space: wrist->middle knuckle if known, else scale by how far tip->palm moved
        if self.lm is not None:
            size = dist(fn(self.lm[0]), fn(self.lm[9]))
        else:
            before = dist(self.tip, self.palm) or 1e-4
            size = self.size * dist(tip, palm) / before
        lm = [fn(p) for p in self.lm] if self.lm is not None else None
        return Hand(tip, palm, max(size, 1e-4), self.fingers, thumb, lm, self.side, self.score, self.id)


def count_fingers(lm):
    """Fingers held up from 21 landmarks: a finger is up when its tip is clearly farther from the wrist
    than its middle joint; the thumb when its tip is clearly away from the little-finger knuckle."""
    w = lm[WRIST]
    up = sum(1 for tip, pip in _FINGERS if dist(lm[tip], w) > dist(lm[pip], w) * 1.12)
    if dist(lm[THUMB_TIP], lm[17]) > dist(lm[THUMB_IP], lm[17]) * 1.1 and dist(lm[THUMB_TIP], lm[5]) > \
            dist(lm[0], lm[9]) * 0.45:
        up += 1
    return up


class OneEuro:
    """1 Euro filter (Casiez 2012) on an (x, y) point: smooth when slow, little lag when fast."""

    def __init__(self, min_cutoff=1.2, beta=8.0, d_cutoff=1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.x = self.dx = None
        self.t = None

    @staticmethod
    def _alpha(cutoff, dt):
        r = 2 * math.pi * cutoff * dt
        return r / (r + 1)

    def __call__(self, p, t):
        if self.x is None or t <= self.t:
            self.x, self.dx, self.t = tuple(p), (0.0, 0.0), t
            return self.x
        dt = min(t - self.t, 0.5)
        dx = ((p[0] - self.x[0]) / dt, (p[1] - self.x[1]) / dt)
        ad = self._alpha(self.d_cutoff, dt)
        self.dx = (ad * dx[0] + (1 - ad) * self.dx[0], ad * dx[1] + (1 - ad) * self.dx[1])
        speed = math.hypot(*self.dx)
        a = self._alpha(self.min_cutoff + self.beta * speed, dt)
        self.x = (a * p[0] + (1 - a) * self.x[0], a * p[1] + (1 - a) * self.x[1])
        self.t = t
        return self.x


class Tracks:
    """Gives each hand a steady id (nearest palm to last frame's) and smooths tip, thumb and palm.
    A hand unseen for longer than `grace` seconds is dropped; its id is never reused."""

    def __init__(self, grace=0.25, jump=0.25, smooth=True):
        self.grace, self.jump, self.smooth = grace, jump, smooth
        self.live = {}  # id -> {"palm", "seen", "f": {name: OneEuro}}
        self.next_id = 1

    def update(self, hands, t):
        free = dict(self.live)
        out = []
        for h in sorted(hands, key=lambda h: -h.score):
            best, bd = None, self.jump
            for hid, tr in free.items():
                d = dist(tr["palm"], h.palm)
                if d < bd:
                    best, bd = hid, d
            if best is None:
                best, self.next_id = self.next_id, self.next_id + 1
                self.live[best] = {"f": {}}
            else:
                free.pop(best)
            tr = self.live[best]
            tr["palm"], tr["seen"] = h.palm, t
            if self.smooth:
                f = tr["f"]
                h.tip = f.setdefault("tip", OneEuro())(h.tip, t)
                h.palm = f.setdefault("palm", OneEuro(0.8, 4.0))(h.palm, t)
                if h.thumb is not None:
                    h.thumb = f.setdefault("thumb", OneEuro())(h.thumb, t)
            h.id = best
            out.append(h)
        for hid, tr in list(self.live.items()):
            if t - tr.get("seen", t) > self.grace:
                del self.live[hid]
        return out


# ---------------------------------------------------------------- finders

class MediaPipeHands:
    """MediaPipe Hand Landmarker (tasks API), VIDEO mode, up to `hands` hands."""
    name = "mediapipe"

    def __init__(self, model_path, hands=2, min_conf=0.5):
        from mediapipe.tasks.python import BaseOptions, vision
        import mediapipe as mp
        self.mp = mp
        opts = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model_path), running_mode=vision.RunningMode.VIDEO,
            num_hands=hands, min_hand_detection_confidence=min_conf, min_hand_presence_confidence=min_conf,
            min_tracking_confidence=min_conf)
        self.det = vision.HandLandmarker.create_from_options(opts)
        self.last_ms = -1

    def detect(self, frame, t):
        import numpy as np
        ms = max(int(t * 1000), self.last_ms + 1)  # VIDEO mode needs rising timestamps
        self.last_ms = ms
        rgb = np.ascontiguousarray(frame[:, :, ::-1]) if frame.ndim == 3 else np.dstack([frame] * 3)
        res = self.det.detect_for_video(self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb), ms)
        out = []
        for i, lms in enumerate(res.hand_landmarks or []):
            side, score = "", 1.0
            if res.handedness and i < len(res.handedness) and res.handedness[i]:
                side, score = res.handedness[i][0].category_name, float(res.handedness[i][0].score)
            out.append(Hand.from_landmarks([(p.x, p.y) for p in lms], side, score))
        return out

    def close(self):
        try:
            self.det.close()
        except Exception:
            pass


class ContourHands:
    """OpenCV fallback: skin pixels (YCrCb) -> the 2 biggest blobs -> fingertip = the hull point farthest
    from where the arm enters the picture; fingers from convexity defects. Rough, no thumb/pinch."""
    name = "opencv"

    def __init__(self, cv2, min_area=0.01, hands=2):
        self.cv2, self.min_area, self.hands = cv2, min_area, hands

    def detect(self, frame, t):
        import numpy as np
        cv2 = self.cv2
        h, w = frame.shape[:2]
        ycc = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)
        mask = cv2.inRange(ycc, np.array((0, 135, 85), np.uint8), np.array((255, 180, 135), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        found = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cnts = found[0] if len(found) == 2 else found[1]
        cnts = sorted((c for c in cnts if cv2.contourArea(c) > self.min_area * w * h),
                      key=cv2.contourArea, reverse=True)[:self.hands]
        out = []
        for c in cnts:
            hand = self._hand(c, w, h)
            if hand is not None:
                out.append(hand)
        return out

    def _hand(self, c, w, h):
        cv2 = self.cv2
        pts = c.reshape(-1, 2).astype(float)
        edge = [p for p in pts if p[0] < 3 or p[1] < 3 or p[0] > w - 4 or p[1] > h - 4]
        if edge:  # the arm comes in from a frame edge
            base = (sum(p[0] for p in edge) / len(edge), sum(p[1] for p in edge) / len(edge))
        else:
            base = (w / 2.0, float(h))
        hull = cv2.convexHull(c)
        hp = hull.reshape(-1, 2).astype(float)
        tip = max(hp, key=lambda p: (p[0] - base[0]) ** 2 + (p[1] - base[1]) ** 2)
        m = cv2.moments(c)
        if not m["m00"]:
            return None
        palm = (m["m10"] / m["m00"], m["m01"] / m["m00"])
        area = cv2.contourArea(c)
        size = math.sqrt(area) * 0.6
        solidity = area / max(cv2.contourArea(hull), 1.0)
        fingers = 0
        try:
            idx = cv2.convexHull(c, returnPoints=False)
            defects = cv2.convexityDefects(c, idx)
            if defects is not None:
                fingers = sum(1 for d in defects[:, 0] if d[3] / 256.0 > size * 0.35)
                fingers = min(5, fingers + 1) if fingers else 0
        except Exception:
            pass
        if not fingers:
            fingers = 0 if solidity > 0.88 else 1
        n = lambda p: (p[0] / w, p[1] / h)  # noqa: E731
        return Hand(n(tip), n(palm), size / max(w, h), fingers, None, None, "", 0.6)

    def close(self):
        pass


def model_path(folder, fetch=None, log=print):
    """memory/hand_landmarker.task, downloaded once. '' if it can't be had."""
    path = os.path.join(folder, "hand_landmarker.task")
    if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
        return path
    try:
        if fetch is None:
            import requests
            r = requests.get(MODEL_URL, timeout=60)
            r.raise_for_status()
            data = r.content
        else:
            data = fetch(MODEL_URL)
        os.makedirs(folder, exist_ok=True)
        tmp = path + ".part"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        log("[desk] downloaded the hand model ({} KB)".format(len(data) // 1024))
        return path
    except Exception as e:
        log("[desk] couldn't download the hand model: {}".format(e))
        return ""


def best_finder(folder, log=print, hands=2):
    """MediaPipe if it loads, else OpenCV contours, else None. Says why in the log."""
    try:
        import mediapipe  # noqa: F401
        path = model_path(folder, log=log)
        if path:
            f = MediaPipeHands(path, hands=hands)
            log("[desk] hand tracking: MediaPipe")
            return f
    except Exception as e:
        log("[desk] MediaPipe not usable ({}); install: {}".format(e, INSTALL_HINT))
    try:
        import cv2
        log("[desk] hand tracking: OpenCV fallback (no pinch)")
        return ContourHands(cv2, hands=hands)
    except Exception:
        log("[desk] no hand tracking: needs mediapipe or opencv-python-headless")
        return None


def now():
    return time.monotonic()
