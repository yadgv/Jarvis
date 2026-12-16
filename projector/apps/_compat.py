"""The shared projector interface, with a local stand-in until the core lands.

The projector core (projector/events.py, scene.py, display.py, modes.py) is
owned by the core thread. Desk apps import Event, Scene, SceneObject and
RecordingCanvas from here: the real ones when they exist, small look-alikes
otherwise (same signatures), so the apps run and test either way.

Canvas (projector.display.Canvas), all coords normalized 0..1, colours '#rrggbb':
    rect(x, y, w, h, color, fill=None, width=2, radius=0)
    circle(cx, cy, r, color, fill=None, width=2)        r = fraction of HEIGHT
    line(x1, y1, x2, y2, color, width=2)
    polyline(points, color, width=2, closed=False, fill=None)
    text(x, y, s, size=0.04, color, align='center', bold=False)   y = middle
    image(x, y, w, h, src)
    .aspect (width / height)
"""
import itertools
import time

try:  # the core's real classes, once merged
    from projector.events import Event  # noqa: F401
except Exception:  # pragma: no cover - depends on merge order
    class Event(object):
        def __init__(self, kind, x=0.0, y=0.0, hand_id=0, t=None, data=None):
            self.kind = kind
            self.x = float(x)
            self.y = float(y)
            self.hand_id = hand_id
            self.t = time.time() if t is None else t
            self.data = data

        def __repr__(self):
            return "Event(%s %.3f,%.3f hand=%s)" % (self.kind, self.x, self.y, self.hand_id)

_ids = itertools.count(1)

try:
    from projector.scene import SceneObject, Scene  # noqa: F401
except Exception:  # pragma: no cover
    class SceneObject(object):
        def __init__(self, x=0.0, y=0.0, w=0.1, h=0.1, id=None):
            self.id = id or "obj%d" % next(_ids)
            self.x, self.y, self.w, self.h = x, y, w, h
            self.visible = True
            self.z = 0

        def hit_test(self, x, y):
            return self.x <= x <= self.x + self.w and self.y <= y <= self.y + self.h

        def draw(self, canvas):
            pass

        def on_event(self, event):
            return False

        def update(self, dt):
            pass

    class Scene(object):
        """Topmost hit first; a pinch is captured by its object until pinch_end."""

        def __init__(self):
            self._objects = []
            self._capture = {}

        @property
        def objects(self):
            return sorted(self._objects, key=lambda o: o.z)

        def add(self, obj):
            self._objects.append(obj)
            return obj

        def remove(self, obj_or_id):
            obj = self.find(obj_or_id) if isinstance(obj_or_id, str) else obj_or_id
            if obj in self._objects:
                self._objects.remove(obj)
            for k, v in list(self._capture.items()):
                if v is obj:
                    del self._capture[k]

        def find(self, id):
            for o in self._objects:
                if o.id == id:
                    return o
            return None

        def clear(self):
            self._objects = []
            self._capture = {}

        def dispatch(self, ev):
            if ev.kind in ("pinch_move", "pinch_end") and ev.hand_id in self._capture:
                obj = self._capture[ev.hand_id]
                if ev.kind == "pinch_end":
                    del self._capture[ev.hand_id]
                obj.on_event(ev)
                return obj
            for obj in reversed(self.objects):
                if obj.visible and obj.hit_test(ev.x, ev.y) and obj.on_event(ev):
                    if ev.kind == "pinch_start":
                        self._capture[ev.hand_id] = obj
                    return obj
            return None

        def update(self, dt):
            for o in list(self._objects):
                o.update(dt)

        def draw_all(self, canvas):
            for o in self.objects:
                if o.visible:
                    o.draw(canvas)

try:
    from projector.display import RecordingCanvas  # noqa: F401
except Exception:  # pragma: no cover
    class RecordingCanvas(object):
        """Keeps draw calls: .ops = [(name, kwargs), ...]."""

        def __init__(self, width=1280, height=720):
            self.width, self.height = width, height
            self.aspect = width / float(height)
            self.ops = []

        def rect(self, x, y, w, h, color="#ffffff", fill=None, width=2, radius=0):
            self.ops.append(("rect", dict(x=x, y=y, w=w, h=h, color=color, fill=fill, width=width, radius=radius)))

        def circle(self, cx, cy, r, color="#ffffff", fill=None, width=2):
            self.ops.append(("circle", dict(cx=cx, cy=cy, r=r, color=color, fill=fill, width=width)))

        def line(self, x1, y1, x2, y2, color="#ffffff", width=2):
            self.ops.append(("line", dict(x1=x1, y1=y1, x2=x2, y2=y2, color=color, width=width)))

        def polyline(self, points, color="#ffffff", width=2, closed=False, fill=None):
            self.ops.append(("polyline", dict(points=[tuple(p) for p in points], color=color, width=width,
                                              closed=closed, fill=fill)))

        def text(self, x, y, s, size=0.04, color="#ffffff", align="center", bold=False):
            self.ops.append(("text", dict(x=x, y=y, s=str(s), size=size, color=color, align=align, bold=bold)))

        def image(self, x, y, w, h, src):
            self.ops.append(("image", dict(x=x, y=y, w=w, h=h, src=src)))


def texts(canvas):
    """Every string a RecordingCanvas drew (for tests)."""
    return [kw.get("s") for name, kw in getattr(canvas, "ops", []) if name == "text"]
