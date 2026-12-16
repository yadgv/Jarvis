"""Projector desk apps (projector/apps/, skills/projector_apps.py) with synthetic hand events."""
import math
import random

import pytest

from projector.apps import hooks, registry, shapes
from projector.apps.desk import Desk
from projector.display import RecordingCanvas
from projector.events import Event
from projector.scene import Scene


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def desk():
    store = {}

    def write(d):
        store.clear()
        store.update(d)
    d = Desk(scene=Scene(), read=lambda: dict(store), write=write)
    d.store = store
    return d


@pytest.fixture(autouse=True)
def quiet_hooks(monkeypatch):
    said = []
    for name, fn in (("weather", lambda: "Courtice: snow, -3 degrees."), ("events", lambda: [("09:00", "Lab")]),
                     ("now_playing", lambda: {"title": "Sweden", "artist": "C418", "playing": True}),
                     ("announce", said.append), ("media", said.append), ("open_url", said.append)):
        monkeypatch.setitem(hooks._hooks, name, fn)
    return said


def ev(kind, x, y, hand=0):
    return Event(kind, x, y, hand_id=hand)


def pinch_path(scene, pts, hand=0):
    scene.dispatch(ev("pinch_start", *pts[0], hand=hand))
    for p in pts[1:]:
        scene.dispatch(ev("pinch_move", *p, hand=hand))
    scene.dispatch(ev("pinch_end", *pts[-1], hand=hand))


def test_every_kind_adds_and_draws(desk):
    for kind in registry.KINDS:
        desk.add(kind)
    assert len(desk.objects()) == len(registry.KINDS)
    desk.scene.update(0.05)
    c = RecordingCanvas()
    desk.scene.draw_all(c)
    assert len(c.ops) > 500
    allowed = {"rect": {"x", "y", "w", "h", "color", "fill", "width", "radius"},
               "circle": {"cx", "cy", "r", "color", "fill", "width"},
               "line": {"x1", "y1", "x2", "y2", "color", "width"},
               "polyline": {"points", "color", "width", "closed", "fill"},
               "text": {"x", "y", "s", "size", "color", "align", "bold"}, "image": {"x", "y", "w", "h", "src"}}
    for name, kw in c.ops:
        assert set(kw) <= allowed[name], (name, kw)


def test_new_apps_find_free_spots(desk):
    a = desk.add("sticky")
    b = desk.add("sticky")
    assert (a.x, a.y) != (b.x, b.y)
    assert a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y


def test_drag_by_title_bar_and_resize_by_corner(desk):
    n = desk.add("sticky", x=0.1, y=0.1, text="hi")
    pinch_path(desk.scene, [(0.15, 0.11), (0.35, 0.31)])
    assert (round(n.x, 3), round(n.y, 3)) == (0.3, 0.3)
    w = n.w
    corner = (n.x + n.w - 0.005, n.y + n.h - 0.005)
    pinch_path(desk.scene, [corner, (corner[0] + 0.1, corner[1] + 0.05)])
    assert n.w == pytest.approx(w + 0.1)


def test_two_hand_pinch_scales(desk):
    n = desk.add("sticky", x=0.3, y=0.3)
    w = n.w
    s = desk.scene
    s.dispatch(ev("pinch_start", n.x + 0.02, n.y + 0.02, hand=1))
    s.dispatch(ev("pinch_start", n.x + n.w - 0.04, n.y + n.h - 0.04, hand=2))
    s.dispatch(ev("pinch_move", n.x + n.w + 0.1, n.y + n.h + 0.1, hand=2))
    assert n.w > w * 1.3
    s.dispatch(ev("pinch_end", 0.5, 0.5, hand=2))
    s.dispatch(ev("pinch_end", 0.5, 0.5, hand=1))


def test_tap_x_removes(desk):
    n = desk.add("clock", x=0.4, y=0.4)
    desk.scene.dispatch(ev("tap", n.x + n.w - 0.01, n.y + 0.01))
    assert desk.objects() == [] and desk.store["last desk"] == []


def test_timer_pause_and_ring(desk, quiet_hooks):
    t = desk.add("timer", seconds=60, name="pasta")
    clk = Clock(t.ends - 60)
    t.clock = clk
    clk.t += 20
    desk.scene.dispatch(ev("tap", t.x + t.w / 2, t.y + t.h / 2))
    assert t.paused_left == pytest.approx(40)
    clk.t += 100
    desk.scene.dispatch(ev("tap", t.x + t.w / 2, t.y + t.h / 2))
    clk.t += 41
    desk.scene.update(0.1)
    assert t.rang and "pasta" in quiet_hooks[-1]


def test_pomodoro_goes_to_break(desk, quiet_hooks):
    p = desk.add("pomodoro", focus_min=1)
    p.clock = Clock(p.ends + 1)
    p.update(0.1)
    assert p.phase == "break" and "break" in quiet_hooks[-1].lower()


def test_sketch_to_shape():
    circle = [(0.5 + 0.2 * math.cos(a / 30 * 6.283), 0.5 + 0.2 * math.sin(a / 30 * 6.283)) for a in range(31)]
    assert shapes.classify(circle)[0] == "circle"
    rect = [(0.1, 0.1), (0.5, 0.1), (0.9, 0.11), (0.9, 0.5), (0.89, 0.9), (0.5, 0.9), (0.1, 0.9), (0.1, 0.5), (0.1, 0.12)]
    assert shapes.classify(rect)[0] == "rectangle"
    tri = [(0.5, 0.1), (0.7, 0.5), (0.9, 0.9), (0.5, 0.9), (0.1, 0.9), (0.3, 0.5), (0.49, 0.12)]
    assert shapes.classify(tri)[0] == "triangle"
    assert shapes.classify([(0.1, 0.1), (0.3, 0.2), (0.5, 0.3)])[0] == "line"


def test_draw_pad_strokes_snap_and_fist(desk):
    p = desk.add("draw", x=0.1, y=0.1, snap=True)
    cx, cy, cw, ch = p.content_rect()
    pts = [(cx + (0.5 + 0.3 * math.cos(a / 24 * 6.283)) * cw, cy + (0.45 + 0.3 * math.sin(a / 24 * 6.283)) * ch)
           for a in range(25)]
    pinch_path(desk.scene, pts)
    assert p.shape_names() == ["circle"]
    desk.scene.dispatch(ev("fist", cx + cw / 2, cy + ch / 2))
    assert p.strokes == []


def test_model_spins_by_hand_and_loads_stl(desk, tmp_path):
    m = desk.add("model", x=0.2, y=0.2, model="gear")
    yaw = m.yaw
    cx, cy, cw, ch = m.content_rect()
    pinch_path(desk.scene, [(cx + cw / 2, cy + ch / 2), (cx + cw / 2 + 0.1, cy + ch / 2)])
    assert m.yaw > yaw + 0.3 and (m.x, m.y) == (0.2, 0.2)
    stl = tmp_path / "part.stl"
    stl.write_text("solid p\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 10 0 0\nvertex 0 10 0\n"
                   "endloop\nendfacet\nendsolid p\n")
    part = desk.add("model", path=str(stl))
    assert len(part.edges) == 3 and part.title == "part"


def test_ruler_measures_and_stretches(desk, monkeypatch):
    import config
    monkeypatch.setattr(config, "PROJECTOR_DESK_W_CM", 60, raising=False)
    monkeypatch.setattr(config, "PROJECTOR_DESK_H_CM", 34, raising=False)
    r = desk.add("ruler", x1=0.1, y1=0.5, x2=0.2, y2=0.5)
    assert r.cm() == pytest.approx(6.0)
    pinch_path(desk.scene, [(0.2, 0.5), (0.6, 0.5)])
    assert r.cm() == pytest.approx(30.0)


def test_calculator_taps():
    from projector.apps.tools import Calculator
    c = Calculator()
    for k in "12*3+4=":
        c.press(k)
    assert c.result == "40"


def test_dice_and_coin_roll(desk):
    d = desk.add("dice", count=3, rng=random.Random(1))
    desk.scene.dispatch(ev("tap", d.x + d.w / 2, d.y + d.h / 2))
    assert len(d.values) == 3 and all(1 <= v <= 6 for v in d.values)


def test_music_buttons_call_media(desk, quiet_hooks):
    m = desk.add("music", x=0.1, y=0.1)
    cx, cy, cw, ch = m.content_rect()
    desk.scene.dispatch(ev("tap", cx + cw * 0.9, cy + ch * 0.8))
    assert quiet_hooks[-1] == "next"


def test_todo_tick(desk):
    t = desk.add("todo", items=["a", "b"])
    cx, cy, cw, ch = t.content_rect()
    desk.scene.dispatch(ev("tap", cx + cw / 2, cy + t.row_h(ch) * 0.5))
    assert t.items[0]["done"]


@pytest.mark.parametrize("text,kind,opts", [
    ("put a 10 minute pasta timer", "timer", {"seconds": 600, "name": "pasta"}),
    ("add a sticky note saying buy milk", "sticky", {"text": "buy milk"}),
    ("the arc reactor hologram", "model", {"model": "arc reactor"}),
    ("three dice", "dice", {"count": 3}),
    ("a pomodoro for 50 minutes", "pomodoro", {"focus_min": 50}),
    ("a shape pad", "draw", {"snap": True}),
])
def test_parse_request(text, kind, opts):
    assert registry.parse_request(text) == (kind, opts)


def test_layouts_save_and_load(desk):
    desk.add("sticky", text="study hard")
    desk.add("model", model="globe")
    desk.save_layout("Study")
    desk.clear()
    assert desk.objects() == []
    assert desk.load_layout("study") == "study"
    kinds = sorted(o.kind for o in desk.objects())
    assert kinds == ["model", "sticky"]
    assert desk.find("sticky")[0].text == "study hard" and desk.layouts() == ["study"]


def test_mirrors_into_desk_mode_scene(monkeypatch):
    from projector import modes
    live = Scene()
    state = {"name": None}
    monkeypatch.setattr(modes, "current_name", lambda: state["name"])
    monkeypatch.setattr(modes, "scene", lambda: live)
    d = Desk(read=lambda: {}, write=lambda x: None)
    n = d.add("sticky")
    assert n not in live.objects
    state["name"] = "desk"
    d.sync()
    assert n in live.objects
    live.dispatch(ev("tap", n.x + n.w - 0.01, n.y + 0.01))   # x on the projector removes it from both
    assert d.objects() == [] and live.objects == []


@pytest.mark.parametrize("said,tool", [
    ("put a 10 minute timer on the desk", "desk_add"),
    ("add a sticky note saying call mom to my desk", "desk_add"),
    ("take the timer off the desk", "desk_remove"),
    ("clear the desk", "desk_remove"),
    ("what's on my desk", "desk_list"),
    ("save this desk as study", "desk_layout"),
    ("load my study desk", "desk_layout"),
])
def test_voice_routes_without_model(said, tool):
    from brain import offline
    found = offline._command(said)
    assert found and found[0] == tool


def test_voice_tools_end_to_end(monkeypatch, desk):
    from skills import projector_apps
    monkeypatch.setattr(projector_apps, "get_desk", lambda: desk)
    assert "timer" in projector_apps.desk_add({"request": "a 5 minute tea timer"})
    assert "note" in projector_apps.desk_add({"kind": "sticky", "text": "milk"})
    assert "tea" in projector_apps.desk_list()
    assert "Took" in projector_apps.desk_remove({"what": "timer"})
    assert "Saved" in projector_apps.desk_layout({"action": "save", "name": "kitchen"})
    assert "kitchen" in projector_apps.desk_layout({"action": "list"})


def test_slow_hooks_never_block_a_frame(monkeypatch):
    import time as _t
    hooks._cache.pop("slow", None)
    start = _t.time()
    assert hooks._cached("slow", 60, lambda: _t.sleep(1) or 5) is None
    assert _t.time() - start < 0.2
