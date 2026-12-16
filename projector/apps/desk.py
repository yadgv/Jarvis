"""The desk: which apps are out, where, and saved desk layouts.

    desk = get_desk()
    desk.add("timer", seconds=300)      desk.remove_matching("timer")
    desk.save_layout("study")           desk.load_layout("study")

The live projector Scene comes from projector.modes.scene() (the core) when
desk mode is running; otherwise the desk keeps its own Scene, so voice adds
still work and show up when desk mode starts (desk mode can call
desk.attach(scene)). Layouts live in memory/desk_layouts.json; the current
desk is kept as "last desk" so a restart brings it back.
"""
import threading

from projector.apps import registry
from projector.apps._compat import Scene
from projector.apps.base import DeskObject

FILE = "desk_layouts.json"
LAST = "last desk"
_desk = None
_lock = threading.Lock()


def _store_read():
    try:
        from brain import memory
        data = memory._read(FILE, {})
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _store_write(data):
    try:
        from brain import memory
        memory._write(FILE, data)
    except Exception as e:
        print("[desk apps] couldn't save layouts: %s" % e)


def _overlap(a, b, pad=0.01):
    return not (a[0] + a[2] + pad <= b[0] or b[0] + b[2] + pad <= a[0] or a[1] + a[3] + pad <= b[1] or
                b[1] + b[3] + pad <= a[1])


class Desk(object):
    def __init__(self, scene=None, read=_store_read, write=_store_write):
        self._scene = scene
        self._own = Scene()
        self.read, self.write = read, write

    # ---- scene ----------------------------------------------------------
    @property
    def scene(self):
        if self._scene is not None:
            return self._scene
        try:
            from projector import modes
            live = modes.scene()
            if live is not None:
                self.attach(live)
                return live
        except Exception:
            pass
        return self._own

    def attach(self, scene):
        """Desk mode started: move anything added while it was off onto the live scene."""
        if scene is self._scene:
            return
        for o in list(self._own.objects):
            if isinstance(o, DeskObject):
                self._own.remove(o)
                scene.add(o)
        self._scene = scene

    def detach(self):
        """Desk mode stopped: keep the apps so they come back next time."""
        if self._scene is None:
            return
        for o in self.objects():
            self._own.add(o)
        self._scene = None

    def objects(self):
        return [o for o in self.scene.objects if isinstance(o, DeskObject)]

    # ---- add / remove ---------------------------------------------------
    def free_spot(self, w, h):
        taken = [(o.x, o.y, o.w, o.h) for o in self.objects() if o.kind != "grid"]
        step = 0.02
        y = 0.04
        while y + h <= 0.98:
            x = 0.03
            while x + w <= 0.98:
                if not any(_overlap((x, y, w, h), t) for t in taken):
                    return x, y
                x += step
            y += step
        n = len(taken)
        return min(0.05 + 0.03 * n, 1 - w), min(0.05 + 0.03 * n, 1 - h)

    def add(self, kind, x=None, y=None, **opts):
        obj = registry.create(kind, **opts)
        if x is None or y is None:
            obj.x, obj.y = self.free_spot(obj.w, obj.h) if kind not in ("grid",) else (0.0, 0.0)
        else:
            obj.move_to(x, y)
        if kind == "ruler" and "x1" not in opts:
            obj.setup()
        obj.desk = self
        obj.z = -100 if kind == "grid" else max([o.z for o in self.objects()] + [0]) + 1
        self.scene.add(obj)
        self.autosave()
        return obj

    def remove(self, obj):
        try:
            self.scene.remove(obj)
        except Exception:
            pass
        self.autosave()

    def find(self, words):
        """Apps matching 'timer', 'the sticky note about milk', 'arc reactor', ..."""
        w = (words or "").lower().strip()
        if not w or w in ("all", "everything"):
            return self.objects()
        kind = registry.find_kind(w)
        hits = []
        for o in self.objects():
            text = " ".join(str(v) for v in (o.title, o.label(), getattr(o, "text", ""), getattr(o, "name", ""),
                                             getattr(o, "model", ""))).lower()
            if (kind and o.kind == kind) or w in text:
                hits.append(o)
        if kind and len(hits) > 1:   # 'the note about milk': keep the ones that also match other words
            extra = [t for t in w.split() if len(t) > 3 and registry.find_kind(t) is None]
            better = [o for o in hits if extra and all(t in (getattr(o, "text", "") or o.label()).lower() for t in extra)]
            hits = better or hits
        return hits

    def remove_matching(self, words, everything=False):
        hits = self.find(words)
        if not everything and hits and registry.find_kind(words or "") and len(hits) > 1:
            hits = [max(hits, key=lambda o: o.z)]          # 'remove the timer' = the newest one
        for o in hits:
            self.scene.remove(o)
        if hits:
            self.autosave()
        return hits

    def clear(self):
        for o in self.objects():
            self.scene.remove(o)
        self.autosave()

    def describe(self):
        objs = self.objects()
        if not objs:
            return "The desk is empty."
        return "On the desk: " + "; ".join(o.label() for o in objs) + "."

    # ---- layouts --------------------------------------------------------
    def snapshot(self):
        return [o.to_dict() for o in self.objects()]

    def restore(self, items):
        self.clear_quiet()
        for d in items:
            try:
                obj = registry.create(d["kind"])
            except Exception:
                continue
            obj.apply_dict(d)
            obj.desk = self
            obj.z = -100 if obj.kind == "grid" else len(self.objects()) + 1
            self.scene.add(obj)

    def clear_quiet(self):
        for o in self.objects():
            self.scene.remove(o)

    def autosave(self):
        with _lock:
            data = self.read()
            data[LAST] = self.snapshot()
            self.write(data)

    def save_layout(self, name):
        name = (name or "").strip().lower() or "default"
        with _lock:
            data = self.read()
            data[name] = self.snapshot()
            self.write(data)
        return name

    def load_layout(self, name):
        name = (name or "").strip().lower() or LAST
        data = self.read()
        if name not in data:
            close = [n for n in data if name in n or n in name]
            if not close:
                return None
            name = close[0]
        self.restore(data[name])
        self.autosave()
        return name

    def layouts(self):
        return sorted(n for n in self.read() if n != LAST)

    def delete_layout(self, name):
        name = (name or "").strip().lower()
        with _lock:
            data = self.read()
            if name in data and name != LAST:
                del data[name]
                self.write(data)
                return True
        return False


def get_desk():
    """The one desk Hikari uses; brings back the last desk the first time."""
    global _desk
    if _desk is None:
        _desk = Desk()
        try:
            last = _desk.read().get(LAST)
            if last:
                _desk.restore(last)
        except Exception as e:
            print("[desk apps] couldn't bring back the last desk: %s" % e)
    return _desk
