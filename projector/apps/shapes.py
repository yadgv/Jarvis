"""Sketch to shape: turn a finger stroke into a clean line, circle, triangle,
rectangle or polygon. Pure functions, points are (x, y) tuples."""
import math


def path_len(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def _perp(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    if d == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    return abs(dy * p[0] - dx * p[1] + b[0] * a[1] - b[1] * a[0]) / d


def simplify(pts, eps):
    """Douglas-Peucker."""
    if len(pts) < 3:
        return list(pts)
    i_max, d_max = 0, 0.0
    for i in range(1, len(pts) - 1):
        d = _perp(pts[i], pts[0], pts[-1])
        if d > d_max:
            i_max, d_max = i, d
    if d_max <= eps:
        return [pts[0], pts[-1]]
    return simplify(pts[:i_max + 1], eps)[:-1] + simplify(pts[i_max:], eps)


def _corners_closed(pts, eps):
    """Corners of a closed stroke: split at the point farthest from the start."""
    far = max(range(len(pts)), key=lambda i: math.hypot(pts[i][0] - pts[0][0], pts[i][1] - pts[0][1]))
    a = simplify(pts[:far + 1], eps)
    b = simplify(pts[far:] + [pts[0]], eps)
    corners = a[:-1] + b[:-1]
    # merge corners that sit almost on a straight line
    changed = True
    while changed and len(corners) > 3:
        changed = False
        for i in range(len(corners)):
            p, q, r = corners[i - 1], corners[i], corners[(i + 1) % len(corners)]
            if _perp(q, p, r) < eps * 0.8:
                corners.pop(i)
                changed = True
                break
    return corners


def classify(pts, aspect=1.0):
    """Return (shape, data). aspect = width/height of the space the points live in,
    so circles are judged round on the real desk. Shapes:
      ('dot', [(x, y)])  ('line', [p1, p2])  ('circle', (cx, cy, rx, ry))
      ('triangle'|'rectangle'|'polygon', [corners])  ('free', pts)"""
    pts = [(float(x), float(y)) for x, y in pts]
    if len(pts) < 3:
        return ("dot", pts[:1]) if pts else ("free", [])
    sp = [(x * aspect, y) for x, y in pts]       # square space
    L = path_len(sp)
    if L < 0.02:
        return "dot", [pts[0]]
    chord = math.hypot(sp[-1][0] - sp[0][0], sp[-1][1] - sp[0][1])
    closed = chord < 0.2 * L
    if not closed:
        if chord / L > 0.9:
            return "line", [pts[0], pts[-1]]
        return "free", pts
    # roundness against the stroke's own box, so ovals count as circles too
    x0, x1 = min(p[0] for p in sp), max(p[0] for p in sp)
    y0, y1 = min(p[1] for p in sp), max(p[1] for p in sp)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = max((x1 - x0) / 2, 1e-9), max((y1 - y0) / 2, 1e-9)
    radii = [math.hypot((p[0] - cx) / rx, (p[1] - cy) / ry) for p in sp]
    mean = sum(radii) / len(radii)
    cv = math.sqrt(sum((r - mean) ** 2 for r in radii) / len(radii)) / max(mean, 1e-9)
    corners = _corners_closed(sp, 0.06 * L)
    if cv < 0.07 or (cv < 0.1 and len(corners) > 4):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return "circle", ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2)
    back = [(x / aspect, y) for x, y in corners]
    if len(back) == 3:
        return "triangle", back
    if len(back) == 4:
        xs = [p[0] for p in back]
        ys = [p[1] for p in back]
        return "rectangle", [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
    return "polygon", back


def outline(shape, data, steps=48):
    """Points to draw a classified shape (closed shapes repeat the first point)."""
    if shape == "circle":
        cx, cy, rx, ry = data
        return [(cx + rx * math.cos(2 * math.pi * i / steps), cy + ry * math.sin(2 * math.pi * i / steps))
                for i in range(steps + 1)]
    if shape in ("triangle", "rectangle", "polygon"):
        return list(data) + [data[0]]
    return list(data)
