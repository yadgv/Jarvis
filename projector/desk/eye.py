"""Desk tracking from a camera that another loop already holds (the room hub's camera.Eye).

On the hub (Jetson Nano) the webcam is opened once by camera.Eye, which also runs the GPU pose model
(jetson-inference resnet18-hand, 21 hand points) in hikari-vision. MediaPipe has no wheel for the
Nano's Python 3.8, so desk mode there reads the Eye's newest frame and its GPU hand points instead of
opening the camera a second time:

  EyeSource(eye)    read() -> (ok, frame): the Eye's newest frame (waits briefly for a new one) and
                    keeps the Eye looking fast (about 30 fps with the GPU) while desk mode is on.
  EyeHands(eye)     finder: GPU hand points -> Hand (pinch works); no fresh GPU hands -> the OpenCV
                    skin finder on the same frame (no pinch; hover/tap/fist still work).
  hand_from_kp(kp)  one poseNet hand dict ({"palm": (x, y), "thumb_4": ..., ...}, 0..1) -> Hand.
Py3.8 / stdlib only (cv2 comes from the Eye).
"""
import time

from projector.desk.hands import ContourHands, Hand, dist

_ORDER = ["palm"] + ["{}_{}".format(f, i) for f in ("thumb", "index_finger", "middle_finger", "ring_finger",
                                                         "baby_finger") for i in (1, 2, 3, 4)]
_FINGERS = ("index_finger", "middle_finger", "ring_finger", "baby_finger")
FRESH = 0.4   # s: GPU hand points older than this are stale


def _straight(kp, finger, k=1.12):
    """A finger is up when its tip is clearly farther from the palm than its second joint."""
    palm = kp.get("palm")
    tip = kp.get(finger + "_4") or kp.get(finger + "_3")
    mid = kp.get(finger + "_2") or kp.get(finger + "_1")
    if palm is None or tip is None or mid is None:
        return False
    return dist(tip, palm) > dist(mid, palm) * k


def hand_from_kp(kp, score=1.0):
    """A poseNet hand -> Hand, or None without a palm and an index fingertip."""
    if not kp or kp.get("palm") is None:
        return None
    kp = {k: (float(v[0]), float(v[1])) for k, v in kp.items() if v is not None}
    if all(k in kp for k in _ORDER):  # every point: same maths as MediaPipe's 21 landmarks
        return Hand.from_landmarks([kp[k] for k in _ORDER], score=score)
    tip = kp.get("index_finger_4") or kp.get("index_finger_3")
    if tip is None:
        return None
    palm = kp["palm"]
    knuckle = kp.get("middle_finger_1") or kp.get("index_finger_1")
    size = dist(palm, knuckle) if knuckle else dist(palm, tip) * 0.5
    fingers = sum(1 for f in _FINGERS if _straight(kp, f)) + (1 if _straight(kp, "thumb", 1.15) else 0)
    return Hand(tip, palm, max(size, 0.01), fingers, kp.get("thumb_4"), None, "", score)


class EyeSource:
    """The Eye's newest frame. The Eye keeps the camera; this never opens or closes it."""

    def __init__(self, eye, wait=0.25):
        self.eye, self.wait, self.seen = eye, wait, None

    def read(self):
        eye, end = self.eye, time.monotonic() + self.wait
        while True:
            now = eye.clock()
            eye.viewing_until = max(eye.viewing_until, now + 1.0)  # look fast while desk mode reads
            frame, at = eye.frame, eye.last_frame_at
            if frame is not None and at != self.seen:
                self.seen = at
                return True, frame
            if time.monotonic() >= end:
                return False, None
            time.sleep(0.01)


class EyeHands:
    """GPU hand points from the Eye's pose model; OpenCV skin finder when there are none."""

    def __init__(self, eye, cv2=None):
        self.eye, self.fallback, self.used = eye, None, "none"
        cv2 = cv2 if cv2 is not None else _cv2()
        if cv2 is not None:
            self.fallback = ContourHands(cv2)

    @property
    def name(self):
        gpu = self.eye.gpu is not None and _call(self.eye.gpu, "live")
        return "GPU hand points" if gpu else ("OpenCV skin finder" if self.fallback else "none")

    def detect(self, frame, t):
        eye = self.eye
        gpu_live = eye.gpu is not None and bool(_call(eye.gpu, "live"))
        skel = eye.skel if eye.skel is not None and eye.clock() - eye.skel_at < FRESH else None
        if skel is not None:
            out = []
            for h in skel.get("hands") or []:
                hand = hand_from_kp(h.get("kp") or {}, float(h.get("score") or 1.0))
                if hand is not None:
                    out.append(hand)
            if out or gpu_live:
                self.used = "gpu"
                return out[:2]
        if gpu_live:
            # The GPU is running but its newest answer is late (it's slower than the camera). Never mix in the
            # skin finder then: its fingertip sits somewhere else and has no thumb, so the cursor jumped and
            # pinches broke every time the two swapped (ziad, Dec 16: "gestures tweaking out").
            self.used = "gpu"
            return []
        if self.fallback is None:
            return []
        self.used = "opencv"
        return self.fallback.detect(frame, t)


def want_hands(eye, on):
    """Make the Eye ask its GPU for hands every frame (even with nobody's body in view: the camera
    looks down at the desk) while on() is true; keeps any earlier want_hands hook."""
    prev = getattr(eye, "want_hands", None)

    def hook():
        if on():
            return "always"
        return prev() if prev else None
    eye.want_hands = hook
    return hook


def _call(obj, name):
    fn = getattr(obj, name, None)
    try:
        return fn() if callable(fn) else fn
    except Exception:
        return False


def _cv2():
    try:
        import cv2
        return cv2
    except Exception:
        return None
