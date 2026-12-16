"""Desk mode hand tracking (projector/desk): calibration, gestures, tracker, fake camera. No webcam,
no MediaPipe, no OpenCV needed."""
import math
import os
import time

import numpy as np
import pytest

from projector.desk import calibrate as cb
from projector.desk import fake
from projector.desk.events import KINDS, make
from projector.desk.gestures import Gestures
from projector.desk.hands import Hand, OneEuro, Tracks, count_fingers
from projector.desk.tracker import DeskTracker

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "desk")


# ---------------------------------------------------------------- helpers

def cam_from_proj(mirror=False, turn=0):
    """A believable camera: sees the projection a bit small, shifted, tilted, maybe mirrored/turned."""
    src = [(0, 0), (1, 0), (1, 1), (0, 1)]
    dst = [(0.18, 0.12), (0.84, 0.16), (0.9, 0.88), (0.12, 0.82)]
    h = cb.homography(src, dst)
    flip = np.eye(3)
    if mirror:
        flip = np.array([[-1, 0, 1], [0, 1, 0], [0, 0, 1.0]]) @ flip
    for _ in range(turn):
        flip = np.array([[0, -1, 1], [1, 0, 0], [0, 0, 1.0]]) @ flip
    return flip @ h


def render(h_pc, dots, w=200, hgt=150):
    """Camera picture (gray) of projected dots [(x, y, r)]; h_pc maps projector -> camera."""
    inv = np.linalg.inv(h_pc)
    ys, xs = np.mgrid[0:hgt, 0:w]
    pts = np.stack([(xs + 0.5) / w, (ys + 0.5) / hgt, np.ones_like(xs, float)], -1) @ inv.T
    px, py = pts[..., 0] / pts[..., 2], pts[..., 1] / pts[..., 2]
    img = np.full((hgt, w), 20.0)
    for x, y, r in dots:
        img[(px - x) ** 2 + (py - y) ** 2 < r * r] = 230
    return np.dstack([img] * 3)


def lit_frames(h_pc):
    dots = [(x, y, cb.DOT_R) for x, y in cb.GRID] + [(cb.KEY[0], cb.KEY[1], cb.KEY_R)]
    return render(h_pc, []), render(h_pc, dots)


class Clock:
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t


def run(script_steps, until, fps=30):
    """Feed a Script through a tracker frame by frame; all events."""
    tr = DeskTracker(folder=None or "/nonexistent-desk", finder=fake.Script(script_steps),
                     calibration=Ident(), post_to_core=False, log=lambda *a: None)
    out = []
    t = 0.0
    while t <= until:
        out += tr.process(None, t)
        t += 1.0 / fps
    return out


class Ident:
    done, error, nudge = True, 0.0, [0, 0]

    def __call__(self, p):
        return p


def kinds(evs):
    return [e.kind for e in evs if e.kind != "hand_move"]


# ---------------------------------------------------------------- calibration

def test_homography_round_trip():
    h = cam_from_proj()
    src = [(0.1, 0.1), (0.9, 0.2), (0.7, 0.8), (0.2, 0.9), (0.5, 0.5)]
    dst = [cb.apply(h, p) for p in src]
    back = cb.homography(dst, src)
    for p, q in zip(dst, src):
        assert cb.apply(back, p) == pytest.approx(q, abs=1e-6)


@pytest.mark.parametrize("mirror,turn", [(False, 0), (True, 0), (False, 2), (True, 1), (False, 3)])
def test_calibration_finds_dots_any_camera_orientation(mirror, turn):
    h_pc = cam_from_proj(mirror, turn)
    dark, lit = lit_frames(h_pc)
    dots = cb.find_dots(dark, lit)
    assert len(dots) == 10
    h, err = cb.solve(dots)
    assert h is not None, err
    assert err < 0.03
    for p in [(0.3, 0.4), (0.8, 0.7), (0.5, 0.5)]:  # camera point of a projector spot maps back to it
        assert cb.apply(h, cb.apply(h_pc, p)) == pytest.approx(p, abs=0.02)


def test_calibration_fails_cleanly_without_dots():
    h, why = cb.solve(cb.find_dots(render(np.eye(3), []), render(np.eye(3), [])))
    assert h is None and "dots" in why


def test_calibrator_steps_save_and_nudge(tmp_path):
    cal = cb.Calibration(str(tmp_path))
    assert not cal.done and cal((0.3, 0.4)) == pytest.approx((0.3, 0.4))
    h_pc = cam_from_proj(mirror=True)
    dark, lit = lit_frames(h_pc)
    clock = Clock()
    c = cb.Calibrator(cal, clock=clock)
    assert c.dots() == []  # dark first
    c.feed(dark, 0.1)      # not settled yet
    c.feed(dark, 1.0)
    assert c.phase == "lit" and len(c.dots()) == 10
    c.feed(lit, 1.5)
    c.feed(lit, 2.0)
    assert c.result == (True, "Desk calibrated, sir.")
    again = cb.Calibration(str(tmp_path))  # saved
    assert again.done
    p = cb.apply(h_pc, (0.6, 0.3))
    assert again(p) == pytest.approx((0.6, 0.3), abs=0.02)
    again.move(-0.01, 0.02)
    assert cb.Calibration(str(tmp_path))(p) == pytest.approx((0.59, 0.32), abs=0.02)
    again.reset_nudge()
    assert again.nudge == [0.0, 0.0]


def test_calibrator_gives_up_after_three_tries(tmp_path):
    c = cb.Calibrator(cb.Calibration(str(tmp_path)))
    blank = render(np.eye(3), [])
    t = 0.0
    while c.active and t < 20:
        t += 0.8
        c.feed(blank, t)
    assert c.phase == "failed" and c.result[0] is False


# ---------------------------------------------------------------- hands

def test_finger_counts_from_landmarks():
    assert count_fingers(fake.synth_hand(0.5, 0.5, "open")) == 5
    assert count_fingers(fake.synth_hand(0.5, 0.5, "fist")) == 0
    assert 1 <= count_fingers(fake.synth_hand(0.5, 0.5, "point")) <= 2
    h = Hand.from_landmarks(fake.synth_hand(0.4, 0.3, "point"))
    assert h.tip == pytest.approx((0.4, 0.3))
    assert Hand.from_landmarks(fake.synth_hand(0.4, 0.3, "pinch")).pinch < 0.2
    assert h.pinch > 0.5


def test_one_euro_steadies_jitter():
    f = OneEuro()
    rng = np.random.default_rng(1)
    raw = [(0.5 + rng.normal(0, 0.004), 0.5) for _ in range(60)]
    out = [f(p, i / 30) for i, p in enumerate(raw)]
    assert np.std([p[0] for p in out[10:]]) < np.std([p[0] for p in raw[10:]]) * 0.6


def test_tracks_keep_ids_and_drop_lost_hands():
    tr = Tracks(smooth=False)
    a = tr.update([Hand.from_landmarks(fake.synth_hand(0.2, 0.5)), Hand.from_landmarks(fake.synth_hand(0.8, 0.5))], 0)
    ids = {round(h.tip[0], 1): h.id for h in a}
    b = tr.update([Hand.from_landmarks(fake.synth_hand(0.82, 0.5)), Hand.from_landmarks(fake.synth_hand(0.22, 0.5))], 0.03)
    assert {round(h.tip[0], 1): h.id for h in b} == {0.2: ids[0.2], 0.8: ids[0.8]}
    tr.update([], 1.0)
    c = tr.update([Hand.from_landmarks(fake.synth_hand(0.2, 0.5))], 1.03)
    assert c[0].id not in ids.values()


# ---------------------------------------------------------------- gestures

def test_pinch_drag_start_move_end():
    steps = [(0.0, [fake.synth_hand(0.3, 0.5, "point")]), (0.2, [fake.synth_hand(0.3, 0.5, "pinch")])]
    steps += [(0.2 + i * 0.033, [fake.synth_hand(0.3 + i * 0.01, 0.5, "pinch")]) for i in range(1, 20)]
    steps += [(1.0, [fake.synth_hand(0.5, 0.5, "point")])]
    ev = run(steps, 1.3)
    k = kinds(ev)
    assert k.count("pinch_start") == 1 and k.count("pinch_end") == 1
    assert k.index("pinch_start") < k.index("pinch_move") < k.index("pinch_end")
    moves = [e for e in ev if e.kind == "pinch_move"]
    assert moves[-1].x > moves[0].x + 0.1  # it dragged right
    assert "tap" not in k  # moving, so no dwell tap


def test_dwell_tap_once_then_rearm():
    still = [(0.0, [fake.synth_hand(0.4, 0.4, "point")])]
    ev = run(still, 2.5)
    taps = [e for e in ev if e.kind == "tap"]
    assert len(taps) == 1 and (taps[0].x, taps[0].y) == pytest.approx((0.4, 0.4), abs=0.01)
    dw = [e.data["dwell"] for e in ev if e.kind == "hand_move"]
    assert dw[0] == 0 and max(dw) == 1.0  # progress ring builds up
    moved = still + [(1.5, [fake.synth_hand(0.6, 0.4, "point")])]
    assert kinds(run(moved, 3.0)).count("tap") == 2


def test_fist_and_open_palm_once_each():
    steps = [(0.0, [fake.synth_hand(0.5, 0.5, "fist")]), (1.0, [fake.synth_hand(0.5, 0.5, "open")])]
    k = kinds(run(steps, 2.0))
    assert k.count("fist") == 1 and k.count("open_palm") == 1
    assert k.index("fist") < k.index("open_palm")
    assert "tap" not in k  # fist and open palm don't dwell-tap


def test_lost_hand_ends_its_pinch():
    steps = [(0.0, [fake.synth_hand(0.3, 0.5, "pinch")]), (0.5, [])]
    k = kinds(run(steps, 1.2))
    assert k[0] == "pinch_start" and k[-1] == "pinch_end"


def test_two_hand_pinch_zoom_and_rotate():
    def frame(spread, tilt):
        c, s = math.cos(tilt), math.sin(tilt)
        return [fake.synth_hand(0.5 - spread * c, 0.5 - spread * s, "pinch"),
                fake.synth_hand(0.5 + spread * c, 0.5 + spread * s, "pinch")]
    steps = [(i * 0.033, frame(0.1 + i * 0.005, math.radians(i))) for i in range(30)]
    ev = run(steps, 1.0)
    two = [e for e in ev if e.kind == "pinch_move" and e.data and e.data.get("two_hand")]
    assert two
    last = two[-1].data
    assert last["scale"] > 1.8 and 20 < last["angle"] < 35
    assert last["cx"] == pytest.approx(0.5, abs=0.03)
    assert {e.hand_id for e in two} == {two[0].hand_id, two[0].data["other"]}


def test_hands_off_the_projection_are_ignored():
    ev = run([(0.0, [fake.synth_hand(1.4, 0.5, "point")])], 0.5)
    assert ev == []


def test_events_have_the_shared_shape():
    e = make("tap", 0.1, 0.2, 3, 1.5)
    assert (e.kind, e.x, e.y, e.hand_id, e.t) == ("tap", 0.1, 0.2, 3, 1.5)
    assert set(KINDS) >= {"hand_move", "pinch_start", "pinch_move", "pinch_end", "tap", "fist", "open_palm"}


# ---------------------------------------------------------------- recorded fixture + tracker

def test_recorded_fixture_replays(tmp_path):
    path = os.path.join(FIX, "pinch_drag.json")
    script = fake.Script.load(path)
    tr = DeskTracker(folder=str(tmp_path), finder=script, calibration=Ident(), post_to_core=False,
                     log=lambda *a: None)
    ev = []
    for t in script.times() + [script.times()[-1] + 0.5]:
        ev += tr.process(None, t)
    k = kinds(ev)
    assert "pinch_start" in k and "pinch_end" in k and "tap" in k
    # round trip
    out = tmp_path / "again.json"
    script.save(str(out))
    assert fake.Script.load(str(out)).times() == script.times()


def test_tracker_thread_subscribe_and_stop(tmp_path):
    frames = [object()] * 40
    steps = [(0.0, [fake.synth_hand(0.4, 0.4, "pinch")])]
    tr = DeskTracker(folder=str(tmp_path), source=fake.FakeSource(frames), finder=fake.Script(steps),
                     calibration=Ident(), post_to_core=False, log=lambda *a: None)
    got = []
    off = tr.subscribe(got.append)
    tr.start()
    end = time.time() + 3
    while time.time() < end and not any(e.kind == "pinch_start" for e in got):
        time.sleep(0.02)
    tr.stop()
    assert any(e.kind == "pinch_start" for e in got)
    assert got[-1].kind == "pinch_end"  # stop() lets go of the pinch
    off()
    n = len(got)
    tr.feed_hands([Hand.from_landmarks(fake.synth_hand(0.4, 0.4))], 99.0)
    assert len(got) == n
    assert tr.status()["calibrated"] is True


def test_tracker_calibrates_through_frames(tmp_path):
    h_pc = cam_from_proj(turn=1)
    dark, lit = lit_frames(h_pc)
    cal = cb.Calibration(str(tmp_path))
    tr = DeskTracker(folder=str(tmp_path), finder=fake.Script([]), calibration=cal, post_to_core=False,
                     log=lambda *a: None)
    res = []
    c = tr.calibrate(lambda ok, msg: res.append(ok))
    t = 0.0
    while c.active and t < 10:
        t += 0.25
        tr.process(lit if c.phase == "lit" else dark, t)
    assert res == [True] and cal.done
    # now a fingertip seen by the camera lands where the projector drew it
    cam_pt = cb.apply(h_pc, (0.7, 0.3))
    ev = tr.process(None, t + 0.1)  # no hands from the empty script
    assert ev == []
    ev = tr.feed_hands([Hand.from_landmarks(fake.synth_hand(cam_pt[0], cam_pt[1], size=0.03))], t + 0.2)
    move = [e for e in ev if e.kind == "hand_move"][0]
    assert (move.x, move.y) == pytest.approx((0.7, 0.3), abs=0.02)


# ---------------------------------------------------------------- desk mode + voice

class FakeCanvas:
    width, height = 1280, 720

    def __init__(self):
        self.calls = []

    def rect(self, *a, **kw):
        self.calls.append(("rect", a))

    def circle(self, *a, **kw):
        self.calls.append(("circle", a))

    def text(self, *a, **kw):
        self.calls.append(("text", a))


def test_desk_mode_draws_cursor_and_calibration_dots(tmp_path):
    import projector.desk as desk
    tr = DeskTracker(folder=str(tmp_path), source=fake.FakeSource([]), finder=fake.Script([]),
                     calibration=Ident(), post_to_core=False, log=lambda *a: None)
    m = desk.DeskMode(tracker=tr)
    m.start(None)
    try:
        assert desk.active() is m
        tr.feed_hands([Hand.from_landmarks(fake.synth_hand(0.3, 0.6))], time.monotonic())
        cv = FakeCanvas()
        m.draw_overlay(cv)
        assert any(c[0] == "circle" and c[1][:2] == pytest.approx((0.3, 0.6), abs=0.01) for c in cv.calls)
        m.calibrate()
        tr.calibrator.phase = "lit"
        cv = FakeCanvas()
        m.draw_overlay(cv)
        assert sum(1 for c in cv.calls if c[0] == "circle") == 10
    finally:
        m.stop()
    assert desk.active() is None


def test_desk_voice_tool_and_quick_commands():
    from skills import desk as sd
    assert "desk mode" in sd.desk_control({"action": "calibrate"}).lower()
    assert sd.parse("calibrate the desk") == ("desk_control", {"action": "calibrate"})
    assert sd.parse("Hikari, recalibrate the projector") == ("desk_control", {"action": "calibrate"})
    assert sd.parse("move the cursor left a bit") == ("desk_control", {"action": "nudge", "direction": "left",
                                                                         "amount": "small"})
    assert sd.parse("nudge the cursor up a lot")[1]["amount"] == "big"
    assert sd.parse("reset the nudge")[1]["action"] == "reset_nudge"
    assert sd.parse("is hand tracking working")[1]["action"] == "status"
    assert sd.parse("what's the weather") is None


def test_desk_voice_tool_with_desk_mode(tmp_path):
    import projector.desk as desk
    from skills import desk as sd
    cal = cb.Calibration(str(tmp_path))
    tr = DeskTracker(folder=str(tmp_path), source=fake.FakeSource([]), finder=fake.Script([]),
                     calibration=cal, post_to_core=False, log=lambda *a: None)
    m = desk.DeskMode(tracker=tr)
    m.start(None)
    try:
        assert "Moved it left" in sd.desk_control({"action": "nudge", "direction": "left"})
        assert cal.nudge == [-0.01, 0.0]
        assert sd.desk_control({"action": "reset_nudge"}) and cal.nudge == [0.0, 0.0]
        assert "not calibrated" in sd.desk_control({"action": "status"})
        assert "Calibrating" in sd.desk_control({"action": "calibrate"}) and tr.calibrator.active
    finally:
        m.stop()


def test_room_camera_lets_go_while_desk_tracks():
    from projector.desk import tracker

    class Eye:
        paused = None
    eye = Eye()
    import skills.camera as sc
    old = sc.eye
    sc.eye = lambda: eye
    try:
        tracker._hold_room_camera()
        assert eye.paused() is False
        tracker.OWNS_CAMERA[0] = True
        assert eye.paused() is True
    finally:
        tracker.OWNS_CAMERA[0] = False
        sc.eye = old
