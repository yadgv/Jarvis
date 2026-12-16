"""Projector core: events, scene, canvas, display frame step, modes (no window)."""
import pytest

from projector import display, events, modes
from projector.events import Event
from projector.scene import Scene, SceneObject


class Box(SceneObject):
    def __init__(self, *a, takes=True, **k):
        super().__init__(*a, **k)
        self.takes, self.got = takes, []

    def on_event(self, ev):
        self.got.append(ev.kind)
        return self.takes

    def draw(self, canvas):
        canvas.rect(self.x, self.y, self.w, self.h, color="#ff0000")


def test_event_checks_kind_and_clamps():
    with pytest.raises(ValueError):
        Event("wave", 0.5, 0.5)
    ev = Event("tap", 1.4, -0.2)
    assert (ev.x, ev.y) == (1.0, 0.0) and ev.t and ev.data == {}


def test_drain_merges_hand_moves_per_hand():
    events.clear()
    for x in (0.1, 0.2, 0.3):
        events.post(Event("hand_move", x, 0.5))
    events.post(Event("hand_move", 0.9, 0.5, hand_id=1))
    events.post(Event("pinch_start", 0.3, 0.5))
    got = events.drain()
    assert [(e.kind, e.hand_id, e.x) for e in got] == [
        ("hand_move", 0, 0.3), ("hand_move", 1, 0.9), ("pinch_start", 0, 0.3)]


def test_scene_topmost_fallthrough_and_capture():
    sc = Scene()
    low = sc.add(Box(0, 0, 0.5, 0.5, id="low"))
    top = sc.add(Box(0, 0, 0.5, 0.5, id="top", takes=False))
    top.z = 5
    assert sc.objects[-1] is top
    assert sc.dispatch(Event("tap", 0.2, 0.2)) is low          # top declined, falls through
    assert sc.dispatch(Event("pinch_start", 0.2, 0.2)) is low
    assert sc.dispatch(Event("pinch_move", 0.9, 0.9)) is low    # captured even off the box
    assert sc.dispatch(Event("pinch_end", 0.9, 0.9)) is low
    assert sc.dispatch(Event("pinch_move", 0.9, 0.9)) is None   # released
    assert sc.find("low") is low and sc.remove("low") and sc.find("low") is None


def test_broken_object_doesnt_break_the_scene():
    class Bad(SceneObject):
        def draw(self, canvas):
            raise RuntimeError("boom")
    sc = Scene()
    sc.add(Bad())
    good = sc.add(Box(0.5, 0.5, 0.1, 0.1))
    c = display.RecordingCanvas()
    sc.draw_all(c)
    assert c.ops and c.ops[0][0] == "rect" and good


def test_dim_and_pick_monitor():
    assert display.dim("#ff8000", 0.5) == "#7f4000"
    assert display.dim("#ff8000", 1.0) == "#ff8000"
    screens = [(0, 0, 1920, 1080, True), (1920, 0, 1280, 720, False)]
    assert display.pick_monitor(0, screens) == (1920, 0, 1280, 720)
    assert display.pick_monitor(1, screens) == (0, 0, 1920, 1080)
    assert display.pick_monitor(0, screens[:1]) is None
    assert "2 screens" in display.describe_monitors(screens)


def test_display_step_runs_events_mode_and_scene():
    d = display.Display()
    d.scene = Scene()
    box = d.scene.add(Box(0, 0, 1, 1))
    calls = []

    class M(modes.Mode):
        def update(self, dt):
            calls.append("update")

        def draw_overlay(self, canvas):
            canvas.text(0.5, 0.5, "hi")
    d.mode = M()
    events.clear()
    events.post(Event("tap", 0.5, 0.5))
    c = display.RecordingCanvas()
    d.step(c, 0.033)
    assert box.got == ["tap"] and calls == ["update"]
    assert [op[0] for op in c.ops] == ["rect", "text"]


@pytest.fixture
def fake_display(monkeypatch):
    class Fake(display.Display):
        _on = False

        @property
        def running(self):
            return self._on

        def start(self, rect=None, preview=False):
            self._on, self.rect, self.preview = True, rect, rect is None
            return True

        def stop(self):
            self._on = False
    fake = Fake()
    monkeypatch.setattr(display, "_display", fake)
    monkeypatch.setattr(display, "monitors", lambda: [(0, 0, 1920, 1080, True)])
    return fake


def test_modes_start_switch_stop_and_remember(fake_display):
    assert "preview" in modes.start("desk")
    assert modes.current_name() == "desk" and isinstance(modes.current(), modes._resolve("desk"))  # real desk mode
    assert fake_display.scene is modes.scene() and fake_display.mode is modes.current()
    assert modes.switch("wall").startswith("Wall mode")
    assert modes.last_mode() == "wall"
    assert "Wall mode" in modes.status()
    assert modes.stop() == "Projector off, sir." and modes.current() is None
    assert modes.start().startswith("Wall mode")     # last one
    assert "don't have" in modes.start("ceiling")
    modes.stop()


def test_registered_mode_wins_and_broken_one_falls_back(fake_display):
    started = []

    class Mine(modes.Mode):
        name, title = "wall", "My wall"

        def start(self, scene):
            started.append(scene)

    class Broken(modes.Mode):
        def start(self, scene):
            raise RuntimeError("nope")
    modes.register("wall", Mine)
    modes.register("desk", Broken)
    try:
        assert modes.start("wall").startswith("My wall") and started
        modes.start("desk")
        assert isinstance(modes.current(), modes.DeskPlaceholder)
    finally:
        modes._registry.clear()
        modes.stop()


def test_test_pattern_and_brightness(fake_display):
    modes.start("desk")
    modes.test_pattern(True)
    assert modes.scene().find("test_pattern") is not None
    c = display.RecordingCanvas(1280, 720)
    modes.scene().draw_all(c)
    assert any(op[0] == "text" and "1280 x 720" in op[1]["s"] for op in c.ops)
    modes.test_pattern(False)
    assert modes.scene().find("test_pattern") is None
    assert modes.set_brightness(40) == "Projector at 40%, sir."
    assert abs(fake_display.brightness - 0.4) < 1e-6
    modes.stop()


def test_auto_off_after_quiet(fake_display, monkeypatch):
    monkeypatch.setattr(modes, "_setting", lambda k, d: 1 if k == "projector_auto_off" else d)
    monkeypatch.setattr(modes, "_pc_idle_seconds", lambda: None)
    modes.start("wall")
    stopped = []
    monkeypatch.setattr(modes, "stop", lambda: stopped.append(1))
    modes._state["active_at"] = fake_display.last_event = 0
    modes._check["at"] = 0
    import threading
    monkeypatch.setattr(threading, "Thread", lambda target, daemon: type("T", (), {"start": lambda s: target()})())
    modes._auto_off(0.03)
    assert stopped


def test_voice_commands_parse_without_a_model():
    from skills import projector as p
    assert p.parse("wall mode") == ("projector_mode", {"mode": "wall"})
    assert p.parse("switch to desk mode") == ("projector_mode", {"mode": "desk"})
    assert p.parse("turn off the projector") == ("projector_mode", {"mode": "off"})
    assert p.parse("projector on") == ("projector_mode", {"mode": "on"})
    assert p.parse("what mode is the projector in") == ("projector_mode", {"mode": "status"})
    assert p.parse("projector to 40%") == ("projector_brightness", {"percent": 40})
    assert p.parse("dim the projector") == ("projector_brightness", {"change": "dim"})
    assert p.parse("projector test") == ("projector_test", {"on": True})
    assert p.parse("game mode") is None and p.parse("what mode are you in") is None   # projector off


def test_voice_tools_run(fake_display):
    from skills import projector as p
    assert p.projector_mode({"mode": "desk"}).startswith("Desk mode")
    assert "Desk mode" in p.projector_mode({"mode": "status"})
    assert p.parse("what mode are you in") == ("projector_mode", {"mode": "status"})   # now it's on
    assert p.projector_brightness({"change": "dim"}) == "Projector at 70%, sir."
    assert "No projector" in p.projector_screens({})
    assert p.projector_mode({"mode": "off"}) == "Projector off, sir."


def test_offline_router_and_settings():
    from brain import offline, settings
    assert offline._command(offline._clean("Desk mode.")) == ("projector_mode", {"mode": "desk"})
    d = settings.app_defaults()
    assert d["projector_key"] == "ctrl+alt+p" and d["projector_monitor"] == 0
    assert settings._clean("projector_brightness", 400, 100) == 100


def test_window_shares_the_gui_tk_not_a_second_thread(monkeypatch):
    """'projector on' from a worker thread (hub request) must open a Toplevel of
    the GUI's Tk on the GUI thread, not a second Tk() on its own thread (that crashed Hikari)."""
    import os
    import threading
    import time
    from projector import display
    if os.name != "nt" and not os.environ.get("DISPLAY"):
        pytest.skip("no screen")
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except Exception:
        pytest.skip("no Tk")
    monkeypatch.setitem(display._host, "root", None)
    try:
        display.attach(root)
        d = display.Display()
        out = {}
        t = threading.Thread(target=lambda: out.update(ok=d.start(None)))
        t.start()
        end = time.time() + 5
        while t.is_alive() and time.time() < end:
            root.update()
            time.sleep(0.01)
        assert out.get("ok") and d.running and d._thread is None
        assert isinstance(d._win, tk.Toplevel)
        for _ in range(10):
            root.update()
            time.sleep(0.04)
        assert d.frames > 0
        threading.Thread(target=d.stop).start()
        end = time.time() + 2
        while d._win is not None and time.time() < end:
            root.update()
            time.sleep(0.01)
        assert not d.running and d._win is None
    finally:
        display._host["root"] = None
        root.destroy()
