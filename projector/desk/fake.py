"""Fake desk camera for tests: recorded or made-up hand landmarks, no webcam or MediaPipe.

  synth_hand(x, y, pose, size)  21 landmarks of a hand at (x, y) camera space; pose: point, pinch,
                                open, fist
  Script([(t, [lm21, ...]), ...]) a finder that replays landmarks by time; load(path)/save(path) JSON
  FakeSource(frames)            read() -> (ok, frame) from a list
  record(finder, source, n)     grab n frames of real landmarks to a list (for new fixtures)
"""
import json

from projector.desk.hands import Hand

# a right hand pointing up (wrist at bottom), unit size (wrist -> middle knuckle = 1)
_OPEN = [(0, 0), (-.35, -.2), (-.55, -.45), (-.7, -.7), (-.85, -.9),          # wrist, thumb
         (-.25, -.95), (-.3, -1.35), (-.32, -1.6), (-.34, -1.85),              # index
         (0, -1), (0, -1.45), (0, -1.75), (0, -2.0),                           # middle
         (.22, -.95), (.25, -1.35), (.27, -1.6), (.28, -1.82),                 # ring
         (.42, -.85), (.5, -1.15), (.55, -1.35), (.58, -1.55)]                 # pinky


def _curl(lm, finger_tips):
    lm = list(lm)
    for tip in finger_tips:  # fold tip and dip back onto the knuckle
        mcp = lm[tip - 3]
        lm[tip - 1] = (mcp[0], mcp[1] + 0.15)
        lm[tip] = (mcp[0], mcp[1] + 0.3)
        lm[tip - 2] = (mcp[0], mcp[1] - 0.15)
    return lm


def _pose(pose):
    lm = list(_OPEN)
    if pose == "fist":
        lm = _curl(lm, (8, 12, 16, 20))
        lm[4] = (-.2, -.6)
        lm[3] = (-.35, -.45)
    elif pose in ("point", "pinch"):
        lm = _curl(lm, (12, 16, 20))
        lm[4] = (-.2, -.6)
        lm[3] = (-.35, -.45)
        if pose == "pinch":
            lm[4] = (lm[8][0] + 0.05, lm[8][1] + 0.05)
            lm[3] = (lm[8][0] - 0.1, lm[8][1] + 0.3)
    return lm


def synth_hand(x, y, pose="point", size=0.08):
    """Landmarks with the INDEX TIP at (x, y) (camera space, normalized)."""
    lm = _pose(pose)
    tx, ty = lm[8]
    return [(x + (px - tx) * size, y + (py - ty) * size) for px, py in lm]


class Script:
    """Finder that replays [(t, [landmarks, ...])]: detect(frame, t) gives the hands of the newest
    step at or before t."""
    name = "script"

    def __init__(self, steps):
        self.steps = sorted(steps, key=lambda s: s[0])

    def detect(self, frame, t):
        cur = []
        for st, hands in self.steps:
            if st <= t + 1e-9:
                cur = hands
            else:
                break
        return [Hand.from_landmarks(lm) for lm in cur]

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return cls([(s["t"], s["hands"]) for s in d["steps"]])

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"steps": [{"t": round(t, 4), "hands": [[[round(a, 4), round(b, 4)] for a, b in h]
                                                               for h in hands]} for t, hands in self.steps]}, f)

    def times(self):
        return [t for t, _ in self.steps]


class FakeSource:
    def __init__(self, frames):
        self.frames = list(frames)

    def read(self):
        if not self.frames:
            return False, None
        return True, self.frames.pop(0)


def record(finder, source, n, clock):
    """n frames of real landmarks -> Script (to save as a new fixture)."""
    steps = []
    for _ in range(n):
        ok, frame = source.read()
        if not ok:
            continue
        t = clock()
        steps.append((t, [h.lm for h in finder.detect(frame, t) if h.lm]))
    t0 = steps[0][0] if steps else 0
    return Script([(t - t0, hands) for t, hands in steps])
