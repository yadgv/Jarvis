"""Glowing wireframe 3D models you spin with your hand (like the holograms in
ziad's desk photo). Pinch the model and move to spin it, pinch with a second
hand and pull apart to grow it, tap to stop/start the slow auto-spin.

Built-in models: arc reactor, gear, sphere, globe, cube, torus, icosahedron,
pyramid, cylinder, helix (DNA), engine block, chip. Or any STL file (Hikari's
CAD parts from skills/cad.py)."""
import math
import os
import struct

from projector.apps.base import DeskObject, CYAN, ORANGE, WHITE, mix


def _ring(r, z, n, y=0.0):
    pts = [(r * math.cos(2 * math.pi * i / n), y, r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return [(pts[i], pts[(i + 1) % n]) for i in range(n)], pts


def _box(cx, cy, cz, sx, sy, sz):
    v = [(cx + dx * sx, cy + dy * sy, cz + dz * sz) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
    idx = [(0, 1), (0, 2), (0, 4), (1, 3), (1, 5), (2, 3), (2, 6), (3, 7), (4, 5), (4, 6), (5, 7), (6, 7)]
    return [(v[a], v[b]) for a, b in idx]


def model_edges(name):
    """[(p1, p2, accent)] in -1..1 space."""
    E = []

    def add(edges, accent=False):
        E.extend((a, b, accent) for a, b in edges)

    if name == "cube":
        add(_box(0, 0, 0, 0.7, 0.7, 0.7))
    elif name in ("sphere", "globe"):
        for k in range(1, 8):
            lat = math.pi * k / 8 - math.pi / 2
            add(_ring(math.cos(lat), 0, 32, math.sin(lat))[0])
        for k in range(12):
            a = math.pi * k / 12
            pts = [(math.cos(t) * math.cos(a), math.sin(t), math.cos(t) * math.sin(a))
                   for t in [2 * math.pi * i / 32 for i in range(33)]]
            add(list(zip(pts, pts[1:])), accent=(name == "globe" and k == 0))
    elif name == "torus":
        R, r = 0.65, 0.25
        for k in range(16):
            a = 2 * math.pi * k / 16
            pts = [((R + r * math.cos(t)) * math.cos(a), r * math.sin(t), (R + r * math.cos(t)) * math.sin(a))
                   for t in [2 * math.pi * i / 16 for i in range(17)]]
            add(list(zip(pts, pts[1:])))
        for k in range(8):
            t = 2 * math.pi * k / 8
            add(_ring(R + r * math.cos(t), 0, 32, r * math.sin(t))[0])
    elif name == "icosahedron":
        g = (1 + 5 ** 0.5) / 2
        v = [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g),
             (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]
        s = 0.8 / math.hypot(1, g)
        v = [(a * s, b * s, c * s) for a, b, c in v]
        for i in range(12):
            for j in range(i + 1, 12):
                if abs(math.dist(v[i], v[j]) - 2 * s) < 1e-6:
                    add([(v[i], v[j])])
    elif name == "pyramid":
        base = [(-0.7, -0.5, -0.7), (0.7, -0.5, -0.7), (0.7, -0.5, 0.7), (-0.7, -0.5, 0.7)]
        top = (0, 0.8, 0)
        add([(base[i], base[(i + 1) % 4]) for i in range(4)] + [(b, top) for b in base])
    elif name == "cylinder":
        e1, p1 = _ring(0.55, 0, 32, -0.7)
        e2, p2 = _ring(0.55, 0, 32, 0.7)
        add(e1 + e2 + [(p1[i], p2[i]) for i in range(0, 32, 4)])
    elif name == "helix":
        n = 80
        for strand in (0, math.pi):
            pts = [(0.45 * math.cos(4 * math.pi * i / n + strand), -0.9 + 1.8 * i / n, 0.45 * math.sin(4 * math.pi * i / n + strand))
                   for i in range(n + 1)]
            add(list(zip(pts, pts[1:])), accent=bool(strand))
        for i in range(0, n + 1, 5):
            a = 4 * math.pi * i / n
            yy = -0.9 + 1.8 * i / n
            add([((0.45 * math.cos(a), yy, 0.45 * math.sin(a)), (0.45 * math.cos(a + math.pi), yy, 0.45 * math.sin(a + math.pi)))])
    elif name == "gear":
        teeth = 14
        for y in (-0.15, 0.15):
            pts = []
            for i in range(teeth * 4):
                a = 2 * math.pi * i / (teeth * 4)
                r = 0.85 if (i % 4) in (1, 2) else 0.68
                pts.append((r * math.cos(a), y, r * math.sin(a)))
            add([(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))])
            add(_ring(0.25, 0, 24, y)[0])
        for i in range(0, teeth * 4, 2):
            a = 2 * math.pi * i / (teeth * 4)
            r = 0.85 if (i % 4) in (1, 2) else 0.68
            add([((r * math.cos(a), -0.15, r * math.sin(a)), (r * math.cos(a), 0.15, r * math.sin(a)))])
    elif name == "engine":
        add(_box(0, 0, 0, 0.75, 0.35, 0.45))
        for i in range(4):
            x = -0.55 + i * 0.37
            add(_box(x, 0.5, 0, 0.13, 0.15, 0.3), accent=True)
        add(_box(0, -0.5, 0, 0.6, 0.15, 0.35))
    elif name == "chip":
        add(_box(0, 0, 0, 0.6, 0.08, 0.6))
        for i in range(8):
            t = -0.52 + i * 0.15
            for (x1, z1, x2, z2) in ((t, -0.6, t, -0.85), (t, 0.6, t, 0.85), (-0.6, t, -0.85, t), (0.6, t, 0.85, t)):
                add([((x1, 0, z1), (x2, 0, z2))], accent=True)
        add(_box(0, 0.12, 0, 0.25, 0.04, 0.25), accent=True)
    else:  # arc reactor (default): rings + orange coil blocks, like the photo
        for r in (0.95, 0.8, 0.45, 0.3):
            add(_ring(r, 0, 48, 0.0)[0])
            add(_ring(r, 0, 48, 0.12)[0])
        for i in range(10):
            a = 2 * math.pi * i / 10
            c, s = math.cos(a), math.sin(a)
            for (r1, r2) in ((0.5, 0.75),):
                quad = [(c * r1 - s * 0.08, 0.06, s * r1 + c * 0.08), (c * r2 - s * 0.1, 0.06, s * r2 + c * 0.1),
                        (c * r2 + s * 0.1, 0.06, s * r2 - c * 0.1), (c * r1 + s * 0.08, 0.06, s * r1 - c * 0.08)]
                add([(quad[j], quad[(j + 1) % 4]) for j in range(4)], accent=True)
            add([((c * 0.3, 0.0, s * 0.3), (c * 0.45, 0.0, s * 0.45))])
    return E


def load_stl(path, max_edges=1500):
    """Edges of an STL (ascii or binary), centred and scaled to -1..1."""
    with open(path, "rb") as f:
        data = f.read()
    tris = []
    if data[:5].lower() == b"solid" and b"facet" in data[:400]:
        verts = []
        for line in data.decode("utf-8", "ignore").splitlines():
            p = line.split()
            if p and p[0] == "vertex":
                verts.append(tuple(float(v) for v in p[1:4]))
        tris = [verts[i:i + 3] for i in range(0, len(verts) - 2, 3)]
    else:
        n = struct.unpack("<I", data[80:84])[0]
        for i in range(n):
            off = 84 + i * 50 + 12
            v = struct.unpack("<9f", data[off:off + 36])
            tris.append([v[0:3], v[3:6], v[6:9]])
    if not tris:
        return []
    pts = [p for t in tris for p in t]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    mid = [(a + b) / 2 for a, b in zip(lo, hi)]
    scale = 1.8 / max(max(b - a for a, b in zip(lo, hi)), 1e-9)

    def norm(p):  # STL is z-up; the desk viewer is y-up
        x, y, z = [(p[i] - mid[i]) * scale for i in range(3)]
        return (round(x, 4), round(z, 4), round(-y, 4))

    seen = set()
    for t in tris:
        a, b, c = norm(t[0]), norm(t[1]), norm(t[2])
        for e in ((a, b), (b, c), (c, a)):
            seen.add(tuple(sorted(e)))
    edges = list(seen)
    if len(edges) > max_edges:
        step = len(edges) / float(max_edges)
        edges = [edges[int(i * step)] for i in range(max_edges)]
    return [(a, b, False) for a, b in edges]


MODELS = ("arc reactor", "gear", "sphere", "globe", "cube", "torus", "icosahedron", "pyramid", "cylinder", "helix",
          "engine", "chip")


class Model3D(DeskObject):
    kind = "model"
    title = "Hologram"
    color = CYAN
    default_size = (0.24, 0.4)
    captures_body = True
    scale_from_content = True

    def setup(self, model="arc reactor", path="", **_):
        self.path = path or ""
        self.model = (model or "arc reactor").lower()
        if self.path and os.path.exists(self.path):
            self.edges = load_stl(self.path)
            self.title = os.path.splitext(os.path.basename(self.path))[0][:20]
        else:
            self.model = self.model if self.model in MODELS else "arc reactor"
            self.edges = model_edges(self.model)
            self.title = self.model.title()
        self.yaw, self.pitch = 0.6, -0.45
        self.spin = True
        self.zoom = 1.0
        self._last = None
        self._t = None

    def update(self, dt=0):
        if self.spin and not self._grab:
            self.yaw += 0.5 * (dt or 0)

    def on_tap(self, lx, ly):
        self.spin = not self.spin
        return True

    def on_content_pinch(self, phase, lx, ly, ev):
        if phase == "start":
            self._last = (lx, ly)
            return True
        if self._last is not None:
            dx, dy = lx - self._last[0], ly - self._last[1]
            self.yaw += dx * 4.0
            self.pitch = min(max(self.pitch + dy * 3.0, -1.5), 1.5)
            self._last = None if phase == "end" else (lx, ly)
        return True

    def project(self, p, cx, cy, s, asp):
        x, y, z = p
        cyaw, syaw = math.cos(self.yaw), math.sin(self.yaw)
        x, z = x * cyaw - z * syaw, x * syaw + z * cyaw
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        y, z = y * cp - z * sp, y * sp + z * cp
        f = 3.0 / (3.0 + z)
        return cx + x * s * f / asp, cy - y * s * f, z

    def draw_content(self, c, x, y, w, h):
        asp = getattr(c, "aspect", 16 / 9.0)
        cx, cy = x + w / 2, y + h / 2
        s = min(w * asp, h) * 0.45 * self.zoom
        # floor shadow ring, like a hologram base
        c.circle(cx, y + h * 0.92, min(w * asp, h) * 0.04, color=mix(self.color, f=0.7), width=2)
        far, near = [], []
        for a, b, accent in self.edges:
            pa = self.project(a, cx, cy, s, asp)
            pb = self.project(b, cx, cy, s, asp)
            (far if (pa[2] + pb[2]) > 0 else near).append((pa, pb, accent))
        for group, fade in ((far, 0.55), (near, 0.0)):
            for pa, pb, accent in group:
                col = ORANGE if accent else self.color
                c.line(pa[0], pa[1], pb[0], pb[1], color=mix(col, f=min(fade + 0.25, 0.9)), width=5)
                c.line(pa[0], pa[1], pb[0], pb[1], color=mix(col, WHITE, 0.25) if not fade else mix(col, f=fade), width=1)

    def state(self):
        return {"model": self.model, "path": self.path, "yaw": self.yaw, "pitch": self.pitch, "spin": self.spin}

    def load_state(self, s):
        self.setup(model=s.get("model", "arc reactor"), path=s.get("path", ""))
        self.yaw = float(s.get("yaw", self.yaw))
        self.pitch = float(s.get("pitch", self.pitch))
        self.spin = bool(s.get("spin", True))

    def label(self):
        return "a 3D %s" % (self.title.lower())
