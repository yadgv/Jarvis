"""What the projector shows: a Scene of SceneObjects.

Coordinates are normalized 0..1 in projector space (x of width, y of height).
Everything here runs on the display thread (display.py), so no locks.
"""
import itertools

_ids = itertools.count(1)


class SceneObject:
    """Something on the projected surface. Subclass and override draw();
    on_event() returns True when it used the event."""

    def __init__(self, x=0.0, y=0.0, w=0.1, h=0.1, id=None):
        self.x, self.y, self.w, self.h = float(x), float(y), float(w), float(h)
        self.id = str(id) if id is not None else f"obj{next(_ids)}"
        self.visible = True
        self.z = 0

    def draw(self, canvas):
        pass

    def hit_test(self, x, y) -> bool:
        return self.x <= x <= self.x + self.w and self.y <= y <= self.y + self.h

    def on_event(self, event) -> bool:
        return False

    def update(self, dt):
        pass

    def __repr__(self):
        return f"<{type(self).__name__} {self.id} at {self.x:.2f},{self.y:.2f}>"


class Scene:
    def __init__(self):
        self._objects = []
        self._captured = {}      # hand_id -> object that got pinch_start
        self._listeners = []

    # ----- objects -----
    @property
    def objects(self):
        """Bottom to top (by z, then the order added)."""
        return sorted(self._objects, key=lambda o: o.z)

    def add(self, obj):
        if obj not in self._objects:
            self._objects.append(obj)
        return obj

    def remove(self, obj_or_id):
        obj = self.find(obj_or_id) if isinstance(obj_or_id, str) else obj_or_id
        if obj in self._objects:
            self._objects.remove(obj)
            for hand, o in list(self._captured.items()):
                if o is obj:
                    del self._captured[hand]
            return True
        return False

    def find(self, id):
        for o in self._objects:
            if o.id == id:
                return o
        return None

    def clear(self):
        self._objects.clear()
        self._captured.clear()

    def __len__(self):
        return len(self._objects)

    # ----- events -----
    def on_event(self, fn):
        """fn(event) for every event the scene gets, before objects see it."""
        if fn not in self._listeners:
            self._listeners.append(fn)

    def dispatch(self, event):
        """Give the event to the topmost visible object under it that takes it.
        After pinch_start, that hand's pinch_move/pinch_end go to the same
        object even when the hand leaves it. Returns the object or None."""
        for fn in list(self._listeners):
            try:
                fn(event)
            except Exception as e:
                print(f"[projector] scene listener failed: {e}")
        hand = event.hand_id
        if event.kind in ("pinch_move", "pinch_end") and hand in self._captured:
            obj = self._captured[hand]
            if event.kind == "pinch_end":
                del self._captured[hand]
            self._safe(obj, event)
            return obj
        for obj in reversed(self.objects):
            if obj.visible and obj.hit_test(event.x, event.y) and self._safe(obj, event):
                if event.kind == "pinch_start":
                    self._captured[hand] = obj
                return obj
        return None

    @staticmethod
    def _safe(obj, event):
        try:
            return bool(obj.on_event(event))
        except Exception as e:
            print(f"[projector] {obj!r} on_event failed: {e}")
            return False

    # ----- frames -----
    def update(self, dt):
        for obj in list(self._objects):
            try:
                obj.update(dt)
            except Exception as e:
                print(f"[projector] {obj!r} update failed: {e}")

    def draw_all(self, canvas):
        for obj in self.objects:
            if obj.visible:
                try:
                    obj.draw(canvas)
                except Exception as e:
                    print(f"[projector] {obj!r} draw failed: {e}")
