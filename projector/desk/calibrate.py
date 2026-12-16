"""Camera -> projector calibration for desk mode ("calibrate the desk").

How: the projector shows black, then a 3x3 grid of white dots plus one small "key" dot. The camera's
lit-minus-dark picture gives 10 blobs; the smallest is the key. The 9 grid blobs are put in rows, then
all 8 flips/turns of that order are tried and the one whose homography lands the key dot where it was
drawn wins. So a mirrored, flipped or sideways camera calibrates itself. Then a manual nudge
("move it left a bit") shifts everything by a small offset.

Saved in memory/desk_calibration.json: {"H": 3x3 camera->projector, "nudge": [dx, dy], "error", "at"}.
numpy only (cv2 is used for blobs when it's there, else a small numpy flood fill).
"""
import json
import os
import time

import numpy as np

GRID = [(x, y) for y in (0.15, 0.5, 0.85) for x in (0.15, 0.5, 0.85)]  # row by row, projector space
KEY = (0.325, 0.15)                     # between the first two top dots
DOT_R, KEY_R = 0.035, 0.018             # radius as a share of the projector's height
MAX_ERROR = 0.04                        # key dot must land within this (projector units)
FILE = "desk_calibration.json"


def homography(src, dst):
    """3x3 H with dst ~ H @ src (normalized DLT, least squares over all points)."""
    src, dst = np.asarray(src, float), np.asarray(dst, float)

    def norm(p):
        c = p.mean(0)
        s = np.sqrt(2) / max(np.sqrt(((p - c) ** 2).sum(1)).mean(), 1e-9)
        return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])
    ts, td = norm(src), norm(dst)
    s = (ts @ np.c_[src, np.ones(len(src))].T).T
    d = (td @ np.c_[dst, np.ones(len(dst))].T).T
    rows = []
    for (x, y, _), (u, v, _) in zip(s, d):
        rows.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        rows.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    _, _, vt = np.linalg.svd(np.array(rows))
    h = vt[-1].reshape(3, 3)
    h = np.linalg.inv(td) @ h @ ts
    return h / h[2, 2]


def apply(h, p):
    x, y, w = np.asarray(h) @ np.array([p[0], p[1], 1.0])
    if abs(w) < 1e-12:
        return (float("nan"), float("nan"))
    return (float(x / w), float(y / w))


# ---------------------------------------------------------------- blobs

def _gray(frame):
    f = np.asarray(frame, float)
    return f.mean(2) if f.ndim == 3 else f


def _label(mask):
    """Connected blobs in a bool mask -> [(cx, cy, area)] in pixels (numpy flood fill; small masks)."""
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    out = []
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        stack, sx, sy, n = [(y0, x0)], 0.0, 0.0, 0
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            sx, sy, n = sx + x, sy + y, n + 1
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True
                    stack.append((yy, xx))
        out.append((sx / n, sy / n, n))
    return out


def find_dots(dark, lit, cv2=None, max_side=320):
    """Blobs that lit up between the dark and the lit picture -> [(x, y, area)] normalized 0..1."""
    d = _gray(lit) - _gray(dark)
    h, w = d.shape
    step = max(1, int(max(h, w) / max_side))
    d = d[::step, ::step]
    if d.max() <= 10:
        return []
    mask = d > max(25.0, d.max() * 0.45)
    if cv2 is not None:
        n, _, stats, cent = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
        blobs = [(cent[i][0], cent[i][1], stats[i][4]) for i in range(1, n)]
    else:
        blobs = _label(mask)
    mh, mw = mask.shape
    big = max((b[2] for b in blobs), default=0)
    blobs = [b for b in blobs if b[2] >= max(3, big * 0.05)]  # drop specks
    return [(x / mw, y / mh, a) for x, y, a in blobs]


# ---------------------------------------------------------------- solve

def _orders(grid9):
    """The 9 blobs as a 3x3 list of lists, in all 8 flips/turns."""
    m = [grid9[0:3], grid9[3:6], grid9[6:9]]
    out = []
    for _ in range(4):
        m = [list(r) for r in zip(*m[::-1])]  # turn 90
        out.append(m)
        out.append([r[::-1] for r in m])      # and mirrored
    return [sum(o, []) for o in out]


def solve(dots):
    """10 blobs (camera, normalized) -> (H camera->projector, key error) or (None, why)."""
    if len(dots) != 10:
        return None, "saw {} dots, wanted 10".format(len(dots))
    dots = sorted(dots, key=lambda d: d[2])
    key, grid = dots[0][:2], [d[:2] for d in dots[1:]]
    grid.sort(key=lambda p: p[1])
    rows = [sorted(grid[i:i + 3], key=lambda p: p[0]) for i in (0, 3, 6)]
    best = (None, float("inf"), None)
    for order in _orders(sum(rows, [])):
        h = homography(order, GRID)
        p = apply(h, key)
        err = float(np.hypot(p[0] - KEY[0], p[1] - KEY[1]))
        if err < best[1]:
            best = (h, err, order)
    h, err, order = best
    if err > MAX_ERROR:
        return None, "the dots didn't line up (off by {:.0%})".format(err)
    resid = max(float(np.hypot(*np.subtract(apply(h, c), g))) for c, g in zip(order, GRID))
    return h, max(err, resid)


# ---------------------------------------------------------------- saved calibration

class Calibration:
    """camera->projector mapping + nudge. Without a saved one, the camera picture IS the projector
    picture (identity), so hover still does something before calibrating."""

    def __init__(self, folder):
        self.path = os.path.join(folder, FILE)
        self.h, self.nudge, self.error, self.at = np.eye(3), [0.0, 0.0], None, 0.0
        self.load()

    @property
    def done(self):
        return self.at > 0

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.h = np.array(d["H"], float).reshape(3, 3)
            self.nudge = [float(v) for v in d.get("nudge", (0, 0))]
            self.error, self.at = d.get("error"), float(d.get("at", 0) or 0)
        except Exception:
            pass

    def save(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"H": self.h.tolist(), "nudge": self.nudge, "error": self.error, "at": self.at}, f)
        os.replace(tmp, self.path)

    def set(self, h, error):
        self.h, self.error, self.at = np.asarray(h, float), error, time.time()
        self.save()

    def move(self, dx, dy):
        self.nudge = [round(self.nudge[0] + dx, 4), round(self.nudge[1] + dy, 4)]
        self.save()

    def reset_nudge(self):
        self.nudge = [0.0, 0.0]
        self.save()

    def __call__(self, p):
        x, y = apply(self.h, p)
        return (x + self.nudge[0], y + self.nudge[1])


class Calibrator:
    """The live 'calibrate the desk' steps, driven by the desk mode each frame.
    phase: dark (projector black) -> lit (dots on) -> done/failed. draw(canvas) shows what's needed;
    feed(frame, t) collects pictures; result = (ok, message)."""
    SETTLE = 0.7  # s for the projector + camera exposure to settle on each picture

    def __init__(self, calibration, cv2=None, clock=time.monotonic):
        self.cal, self.cv2, self.clock = calibration, cv2, clock
        self.phase, self.since = "dark", None
        self.dark = self.lit = None
        self.tries, self.result = 0, None

    @property
    def active(self):
        return self.phase in ("dark", "lit")

    def dots(self):
        """What the projector should show now: [(x, y, r)] (r = share of height); [] = all black."""
        if self.phase != "lit":
            return []
        return [(x, y, DOT_R) for x, y in GRID] + [(KEY[0], KEY[1], KEY_R)]

    def feed(self, frame, t=None):
        t = self.clock() if t is None else t
        if self.since is None:
            self.since = t
        if not self.active or t - self.since < self.SETTLE:
            return
        if self.phase == "dark":
            self.dark, self.phase, self.since = frame, "lit", t
            return
        self.lit = frame
        h, why = solve(find_dots(self.dark, self.lit, self.cv2))
        if h is None:
            self.tries += 1
            if self.tries < 3:
                self.phase, self.since = "dark", t
                return
            self.phase, self.result = "failed", (False, "I couldn't see the dots: {}. Dim the room or "
                                                 "point the camera at the whole projected area.".format(why))
            return
        self.cal.set(h, why)
        self.phase, self.result = "done", (True, "Desk calibrated, sir.")
