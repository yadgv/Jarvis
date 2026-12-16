"""Camera wave 2 (camera_kit.py): commands, item memory, gestures, posture, eye breaks, timeline, package watch,
colour, codes, scans, timelapse, privacy, health, and the Eye extras hook."""
import ast
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import camera  # noqa: E402
import camera_kit as kit  # noqa: E402


def test_python_38():
    with open(os.path.join(ROOT, "camera_kit.py"), encoding="utf-8") as f:
        ast.parse(f.read(), feature_version=(3, 8))


@pytest.mark.parametrize("said,kind", [
    ("where are my keys", "where"), ("Hikari, where did I leave my AirPods?", "where"),
    ("remember what's on my desk", "scan_items"), ("scan this page", "scan_doc"), ("scan the whiteboard", "scan_board"),
    ("how long was I at my desk today", "timeline"), ("start a timelapse of my lego build", "timelapse"),
    ("stop the timelapse", "timelapse_stop"), ("map thumbs up to next song", "gesture_map"),
    ("what color is this", "colour"), ("scan this qr code", "code"), ("how dark is it in here", "bright"),
    ("privacy mode for 30 minutes", "privacy"), ("privacy off", "privacy_off"), ("camera health", "health"),
    ("read me this recipe", "recipe"), ("how's my plant", "plant"), ("check on my cat", "pet"),
    ("is my bag packed", "bag"), ("what did i draw", "drawing"), ("count these coins", "count"),
    ("what book is this", "book"), ("can you see my phone", "find_in_view"),
])
def test_commands(said, kind):
    assert kit.command(said)[0] == kind


@pytest.mark.parametrize("said,key,on", [
    ("turn on posture nudges", "posture", True), ("turn off eye breaks", "eyes", False),
    ("turn on the 20 20 20 rule", "eyes", True), ("turn on package watch", "package", True),
    ("turn on gesture shortcuts", "shortcuts", True), ("turn on hand tracking", "pointer", True),
    ("turn on auto lights", "auto_lights", True), ("item memory on", "items", True),
    ("turn on desk timeline", "timeline", True),
])
def test_switch_commands(said, key, on):
    assert kit.command(said) == ("set", (key, on))


def test_old_camera_commands_left_alone():
    for said in ("what's this", "turn on hand control", "camera off", "stop looking", "close your eyes"):
        assert kit.command(said) is None


def test_privacy_minutes():
    assert kit.privacy_minutes(kit.command("privacy mode for 30 minutes")[1]) == 30
    assert kit.privacy_minutes(kit.command("privacy for 2 hours")[1]) == 120
    assert kit.privacy_minutes(kit.command("privacy mode")[1]) == 60


def test_sightings(tmp_path):
    s = kit.Sightings(str(tmp_path))
    assert s.add(kit.parse_items('Sure: [{"item": "Car Keys", "where": "by the mug"}, {"item": "AirPod"}]'), 1000) == 2
    assert s.find("keys")[2] == "by the mug"
    assert s.find("my airpods")[0] == "airpods"
    assert "by the mug" in kit.Sightings(str(tmp_path)).answer("keys", now=1000 + 3600)
    assert "haven't seen" in s.answer("wallet")
    assert kit.parse_items("no json here") == []


def _hand(up=(), thumb=None):
    """A fake 21-point hand: palm at (0.5, 0.5); straight fingers point up."""
    kp = {"palm": (0.5, 0.5)}
    for i, f in enumerate(("index_finger", "middle_finger", "ring_finger", "baby_finger")):
        x = 0.45 + i * 0.03
        kp[f + "_1"], kp[f + "_2"] = (x, 0.45), (x, 0.4)
        kp[f + "_4"] = (x, 0.25) if f in up else (x, 0.43)
    kp["thumb_2"] = (0.42, 0.47)
    kp["thumb_4"] = {"up": (0.42, 0.3), "down": (0.42, 0.7)}.get(thumb, (0.47, 0.48))
    return kp


def test_gestures_from_keypoints():
    assert kit.gesture_from_kp(_hand(("index_finger",))) == "point"
    assert kit.gesture_from_kp(_hand(("index_finger", "middle_finger"))) == "peace"
    assert kit.gesture_from_kp(_hand(("index_finger", "middle_finger", "ring_finger"))) == "three"
    assert kit.gesture_from_kp(_hand(("index_finger", "middle_finger", "ring_finger", "baby_finger"))) == "open"
    assert kit.gesture_from_kp(_hand(thumb="up")) == "thumbs_up"
    assert kit.gesture_from_kp(_hand(thumb="down")) == "thumbs_down"
    assert kit.gesture_from_kp(_hand()) == "fist"
    assert kit.fingertip_from_kp(_hand(("index_finger",)))[:2] == (0.45, 0.25)


def test_gesture_hold_fires_once():
    h = kit.GestureHold(hold=0.8, gap=4)
    assert h.feed("peace", 0) is None and h.feed("peace", 0.5) is None
    assert h.feed("peace", 0.9) == "peace"
    assert h.feed("peace", 2.0) is None  # cooldown
    assert h.feed("point", 2.1) is None


def test_parse_action():
    assert kit.parse_action("next song") == "next"
    assert kit.parse_action("pause the music") == "play_pause"
    assert kit.parse_action("turn on study mode") == "say:turn on study mode"


def test_posture_and_eye_breaks():
    p = kit.Posture()
    for t in range(25):
        assert p.feed((0.4, 0.6, 0.2, 0.4), t * 2) is None
    t0 = 100
    out = [p.feed((0.4, 0.6, 0.4, 0.6), t0 + t * 2) for t in range(35)]  # head 0.2 lower for 70 s
    assert "slouch" in out
    e = kit.EyeBreaks(every=60, reset=10)
    assert not e.feed(True, 0) and e.feed(True, 61)
    e.feed(False, 70)
    e.feed(False, 85)
    assert not e.feed(True, 90)


def test_timeline(tmp_path):
    t = kit.Timeline(str(tmp_path))
    base = 1765900800.0  # a fixed day
    for s in range(0, 1800, 30):
        t.feed(True, base + s)
    t.feed(False, base + 1800)
    day = kit.datetime.fromtimestamp(base).strftime("%Y-%m-%d")
    assert "29 min" in kit.Timeline(str(tmp_path)).summary(day, base + 2000)


def test_left_behind():
    lb = kit.LeftBehind()
    bg = np.zeros((120, 160), np.uint8)
    for t in range(5):
        assert lb.feed(bg, False, t) is None
    box = bg.copy()
    box[40:80, 60:100] = 200
    assert lb.feed(box, True, 10) is None  # someone dropping it off
    got = [lb.feed(box, False, 11 + t) for t in range(25)]
    assert any(g for g in got)


def test_colour_name():
    assert kit.colour_name((30, 30, 210))[0] == "red"  # BGR
    assert kit.colour_name((210, 80, 40))[0] == "blue"
    f = np.zeros((100, 100, 3), np.uint8)
    f[:, :] = (40, 160, 60)
    assert kit.centre_colour(f)[0] == "green"


def test_upc_lookup():
    class R:
        status_code = 200

        def json(self):
            return {"items": [{"title": "Apple AirPods Pro"}]}
    assert kit.upc_lookup("0194252818381", get=lambda *a, **k: R()) == "Apple AirPods Pro"
    assert kit.upc_lookup("12", get=lambda *a, **k: R()) is None


def test_save_scan(tmp_path):
    note, title = kit.save_scan(str(tmp_path), b"\xff\xd8jpeg", "# Notes\n- a\nTitle: Chem notes", "page", 1765900800)
    assert title == "Chem notes"
    text = open(note, encoding="utf-8").read()
    assert "# Chem notes" in text and "Title:" not in text and ".jpg]]" in text


class FakeEye:
    def __init__(self):
        import threading
        self.extras, self.want_hands, self.heads, self.skel, self.skel_at = [], None, [], None, -1e9
        self.share, self.last_move, self.last_frame_at, self.fps, self.cap, self.gpu = 0.0, -1e9, 0, 0.0, None, None
        self.frame, self.lock, self.on, self.palm, self.palm_at, self.burst_until = None, threading.Lock(), True, None, -1e9, 0
        self.settings = camera.Settings("/nonexistent")

    def seen(self, now=None):
        return True

    def is_on(self):
        return self.on

    def turn(self, on):
        self.on = on
        return "on" if on else "off"

    def error(self):
        return ""

    def snapshot(self, max_side=1024):
        return None

    def _call(self, fn, *a):
        return fn(*a) if fn else None

    busy = None


def test_kit_privacy_switches_and_health(tmp_path):
    e = FakeEye()
    now = [1000.0]
    k = kit.Kit(str(tmp_path), e, log=lambda *a: None, clock=lambda: now[0])
    assert k.feed in e.extras and e.want_hands() is False
    assert "until" in k.handle("privacy mode for 10 minutes") and not e.on
    now[0] += 11 * 60
    k.feed(e, None, now[0])
    assert e.on  # back on by itself
    assert "Posture nudges on" in k.handle("turn on posture nudges")
    assert kit.KitSettings(str(tmp_path)).get("posture") is True
    assert "next" in k.handle("map peace sign to next song") or "peace" in k.handle("what are my gestures")
    assert kit.KitSettings(str(tmp_path)).get("gestures")["peace"] == "next"
    h = k.health()
    assert h["checks"] and "spoken" in h and "posture" in h["features"]
    assert k.handle("where are my packages") is None  # mail watch's
    assert k.handle("hello there") is None


def test_kit_gesture_runs_action(tmp_path):
    e = FakeEye()
    done = []
    k = kit.Kit(str(tmp_path), e, log=lambda *a: None, action=done.append)
    k.settings.set(shortcuts=True)
    k._do_action("peace", "play_pause")
    assert done == ["play_pause"]


def test_eye_runs_extras():
    pytest.importorskip("cv2")
    eye = camera.Eye("/nonexistent", log=lambda *a: None)
    seen = []
    eye.extras.append(lambda ey, frame, now, ev: seen.append(now))
    eye.extras.append(lambda *a: 1 / 0)  # a broken extra never stops the loop
    eye.step(np.zeros((120, 160, 3), np.uint8), now=5.0)
    assert seen == [5.0]


def test_document_and_codes_with_opencv(tmp_path):
    cv2 = pytest.importorskip("cv2")
    f = np.full((480, 640, 3), 60, np.uint8)
    pts = np.array([[150, 80], [500, 110], [480, 420], [130, 400]], np.int32)
    cv2.fillPoly(f, [pts], (235, 235, 235))
    corners = kit.find_page(f)
    assert corners is not None
    pic, found = kit.document_picture(f)
    assert found and pic[:2] == b"\xff\xd8"
    assert kit.read_codes(np.zeros((100, 100, 3), np.uint8)) == []


def test_timelapse(tmp_path):
    pytest.importorskip("cv2")
    t = kit.Timelapse()
    t.start(str(tmp_path), "lego", every=2, now=0)
    for i in range(4):
        t.feed(np.full((120, 160, 3), i * 40, np.uint8), i * 3)
    path, n = t.stop()
    assert n == 4 and not t.running()
