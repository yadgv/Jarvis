"""Webcam (camera.py, skills/camera.py, hub glue): motion, wave, break nudges, room watch, privacy switch,
spoken commands, free vision, and the PC skill's free-first / ask-before-Claude path."""
import ast
import socket
import time
import json
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import camera  # noqa: E402


def blank(v=0):
    return np.full((120, 160, 3), v, dtype=np.uint8)


def with_box(x, w=30, v=255):
    f = blank()
    f[30:90, x:x + w] = v
    return f


def test_python_38():
    for p in ("camera.py", os.path.join("hub", "nano_hub.py"), os.path.join("hub", "phone_api.py"),
              os.path.join("hub", "hub_telegram.py")):
        with open(os.path.join(ROOT, p), encoding="utf-8") as f:
            ast.parse(f.read(), feature_version=(3, 8))


def test_motion_sees_change_and_its_side():
    m = camera.Motion()
    assert m.feed(camera.small_gray(blank())) == (0.0, None)
    share, x = m.feed(camera.small_gray(with_box(120)))
    assert share > camera.BIG_MOVE and x > 0.6
    assert m.feed(camera.small_gray(blank()))[0] < camera.MOVE_MIN  # one frame doesn't move the background much


def test_wave_needs_back_and_forth():
    w = camera.Wave()
    assert not any(w.feed(x / 10.0, t * 0.15) for t, x in enumerate(range(1, 10)))  # walking past
    w = camera.Wave()
    hits = [w.feed(x, t * 0.15) for t, x in enumerate([0.3, 0.6] * 5)]
    assert hits.count(True) == 1
    assert not any(w.feed(x, 2.0 + t * 0.15) for t, x in enumerate([0.3, 0.6] * 5))  # cooldown


def test_wave_ignores_jitter_and_broken_swings():
    w = camera.Wave()
    assert not any(w.feed(x, t * 0.15) for t, x in enumerate([0.45, 0.52] * 8))  # small fidgeting
    w = camera.Wave()
    xs = [0.3, 0.6, 0.3, 0.6, None, None, None, None, None, 0.3, 0.6, 0.3]  # a pause in the middle
    assert not any(w.feed(x, t * 0.15) for t, x in enumerate(xs))


def test_whole_picture_changes_are_not_a_wave(tmp_path):
    waves = []
    e, clock = make_eye(tmp_path, on_wave=lambda: waves.append(1))
    for i in range(20):  # the light flicking: the whole frame changes back and forth
        clock[0] += 0.15
        e.step(blank(255 if i % 2 else 0), clock[0])
    assert waves == []


def test_waving_alone_never_mutes(tmp_path):
    waves = []
    e, clock = make_eye(tmp_path, on_wave=lambda *a: waves.append(a))
    e.settings.set(gesture=True)
    e.step(blank(), clock[0])
    for x in [20, 50, 80, 110, 80, 50] * 3:
        clock[0] += 0.1
        e.step(with_box(x, w=25), clock[0])
    assert waves == []


def test_hand_control_off_by_default_and_old_wave_key_ignored(tmp_path):
    with open(os.path.join(str(tmp_path), "camera.json"), "w") as f:
        json.dump({"wave": True}, f)
    e, clock = make_eye(tmp_path)
    assert e.settings.get("gesture") is False
    assert "Hand control on" in e.set_wave(True)


def test_palm_hold_needs_an_open_hand_held_still():
    p = camera.PalmHold()
    box = (0.7, 0.85, 0.2, 0.5)
    assert all(p.feed((box, 5), t * 0.2) is None for t in range(7))  # 1.2 s: not yet
    assert "held" in p.feed((box, 5), 1.6)
    p = camera.PalmHold()
    assert all(p.feed((box, 2), t * 0.2) is None for t in range(12))  # a fist / two fingers: no
    p = camera.PalmHold()
    moving = [((0.1 + 0.1 * t, 0.25 + 0.1 * t, 0.2, 0.5), 5) for t in range(8)]
    assert all(p.feed(m, t * 0.25) is None for t, m in enumerate(moving))  # moving hand: no
    p = camera.PalmHold()
    seq = [(box, 5)] * 4 + [None] * 4 + [(box, 5)] * 4
    assert all(p.feed(m, t * 0.2) is None for t, m in enumerate(seq))  # long gap: starts over


def test_find_palm_on_a_drawn_hand():
    if camera.cv2 is None:
        return
    cv2 = camera.cv2
    f = np.zeros((480, 640, 3), np.uint8)
    skin = (120, 150, 200)  # BGR skin tone
    cv2.rectangle(f, (395, 250), (525, 380), skin, -1)  # palm
    for k, top in enumerate((200, 140, 120, 135, 165)):  # spread fingers, rounded tips at different heights
        cv2.rectangle(f, (395 + k * 28, top), (412 + k * 28, 260), skin, -1)
        cv2.circle(f, (403 + k * 28, top), 8, skin, -1)
    got = camera.find_palm(f)
    assert got is not None and got[1] >= 4


def test_sit_timer_nudges_and_resets_after_a_break():
    s = camera.SitTimer(nudge_min=50, reset_min=5)
    got = [s.feed(True, m * 60) for m in range(0, 101)]
    assert [g for g in got if g] == [50, 100]
    assert s.feed(True, 110 * 60) is None  # 10 min gap = a break: starts over
    assert s.start == 110 * 60


def test_settings_persist(tmp_path):
    s = camera.Settings(str(tmp_path))
    assert s.get("on") is True and s.get("watch") == "off"
    s.set(watch="away", on=False, junk=1)
    again = camera.Settings(str(tmp_path))
    assert again.get("watch") == "away" and again.get("on") is False
    assert "junk" not in json.load(open(os.path.join(str(tmp_path), "camera.json")))


class FakeCap:
    def __init__(self, frames):
        self.frames, self.released = list(frames), False

    def read(self):
        return (True, self.frames.pop(0)) if self.frames else (False, None)

    def release(self):
        self.released = True


def make_eye(tmp_path, **kw):
    clock = [1000.0]
    e = camera.Eye(str(tmp_path), log=lambda *a: None, clock=lambda: clock[0], **kw)
    e.detectors = []  # no OpenCV here: motion only
    return e, clock


def test_presence_from_motion_and_leaving(tmp_path):
    seen = []
    e, clock = make_eye(tmp_path, on_presence=seen.append)
    e.step(blank(), clock[0])
    assert seen == [False]
    clock[0] += 1
    assert "arrived" in e.step(with_box(40), clock[0])
    assert seen[-1] is True and e.seen()
    clock[0] += camera.SEEN_FOR + 5
    e.step(blank(), clock[0])
    assert seen[-1] is False and e.empty_for() >= 0


def test_room_watch_away_only_when_out_and_rate_limited(tmp_path):
    alerts, out = [], [False]
    e, clock = make_eye(tmp_path, on_alert=lambda pic, why: alerts.append(why), away=lambda: out[0])
    e.settings.set(watch="away")
    e.step(blank(), clock[0])
    clock[0] += 1
    e.step(with_box(40), clock[0])
    assert alerts == []  # he's home
    out[0] = True
    clock[0] += camera.SEEN_FOR + 5
    e.step(with_box(40), clock[0])  # nobody now (same picture)
    clock[0] += 1
    e.step(with_box(100), clock[0])
    assert len(alerts) == 1 and "showed up" in alerts[0]
    clock[0] += camera.SEEN_FOR + 5
    e.step(with_box(100), clock[0])
    clock[0] += 1
    e.step(with_box(10), clock[0])
    assert len(alerts) == 1  # within WATCH_EVERY


def test_room_watch_off_by_default_and_always(tmp_path):
    alerts = []
    e, clock = make_eye(tmp_path, on_alert=lambda pic, why: alerts.append(why), away=lambda: False)
    e.step(blank(), clock[0])
    clock[0] += 1
    e.step(with_box(40), clock[0])
    assert alerts == []
    e.settings.set(watch="always")
    clock[0] += camera.SEEN_FOR + 5
    e.step(with_box(40), clock[0])
    clock[0] += 1
    e.step(with_box(100), clock[0])
    assert len(alerts) == 1


def test_nudge_held_while_busy(tmp_path):
    nudges, busy = [], [True]
    e, clock = make_eye(tmp_path, on_nudge=nudges.append, busy=lambda: busy[0])
    e.set_nudge(1)
    for i in range(70):
        clock[0] += 1
        e.step(with_box(20 + (i % 2) * 5), clock[0])
    assert nudges == []
    busy[0] = False
    for i in range(70):
        clock[0] += 1
        e.step(with_box(20 + (i % 2) * 5), clock[0])
    assert nudges == [2]


def test_off_releases_the_camera_and_takes_no_pictures(tmp_path):
    e, clock = make_eye(tmp_path)
    cap = FakeCap([blank()])
    e.cap = cap
    assert "light is off" in e.turn(False)
    assert cap.released and e.cap is None and e.frame is None
    assert e.snapshot() is None
    assert "off" in e.status() or "OpenCV" in e.status()
    assert camera.Settings(str(tmp_path)).get("on") is False


def test_loop_stops_when_off(tmp_path):
    e, clock = make_eye(tmp_path, opener=lambda d: FakeCap([blank()] * 3))
    e.turn(False)
    sleeps = []

    def sleep(s):
        sleeps.append(s)
        if len(sleeps) > 2:
            raise StopIteration

    try:
        e.loop(sleep=sleep)
    except StopIteration:
        pass
    assert e.cap is None and sleeps == [2.0, 2.0, 2.0]


def test_commands():
    c = camera.command
    assert c("Hikari, turn off the camera") == "off"
    assert c("camera on") == "on"
    assert c("turn on room watch") == "watch_on"
    assert c("watch my room all the time") == "watch_always"
    assert c("room watch off") == "watch_off"
    assert c("what's this?") == "look"
    assert c("what am I holding") == "look"
    assert c("read this label") == "read"
    assert c("what am I pointing at") == "point"
    assert c("can you check my homework") == "homework"
    assert c("is the camera on") == "status"
    assert c("turn off wave control") == "wave_off"
    assert c("what's this song") is None
    assert c("turn off the lights") is None


class Resp:
    def __init__(self, code, text):
        self.status_code, self._text = code, text

    def json(self):
        return {"choices": [{"message": {"content": self._text}}]}


def test_free_look_gemini_then_github():
    calls = []

    def post(url, **kw):
        calls.append(url)
        return Resp(500, "") if "googleapis" in url else Resp(200, "A can of soup.")

    got = camera.free_look(b"\xff\xd8x", "what?", {"GEMINI_API_KEY": "g", "GITHUB_MODELS_TOKEN": "h"}, post=post)
    assert got == "A can of soup." and calls[0].startswith("https://generativelanguage")
    assert camera.free_look(b"x", "q", {}, post=post) is None


def test_skill_free_first(monkeypatch, tmp_path):
    from skills import camera as skill
    from brain import vision
    monkeypatch.setattr(skill, "_picture", lambda: (b"\xff\xd8pic", "pc"))
    asked = []
    monkeypatch.setattr(vision, "look", lambda img, q, sys_: asked.append(q) or "It's a TI-84 calculator.")
    assert skill.look_with_camera({"kind": "homework"}) == "It's a TI-84 calculator."
    assert "homework" in asked[0]


def test_skill_asks_before_claude(monkeypatch):
    from skills import camera as skill
    from brain import vision, paid
    monkeypatch.setattr(skill, "_picture", lambda: (b"\xff\xd8pic", "pc"))
    monkeypatch.setattr(vision, "look", lambda *a: None)
    monkeypatch.setattr(paid, "allowed", lambda: False)
    monkeypatch.setattr(paid, "asked", lambda *a: None)
    try:
        skill.look_with_camera({"kind": "look"})
        assert False, "should ask first"
    except paid.PaidNeeded:
        pass


def test_skill_camera_off_message(monkeypatch, tmp_path):
    from skills import camera as skill
    e = camera.Eye(str(tmp_path), log=lambda *a: None)
    e.turn(False)
    monkeypatch.setattr(skill, "_eye", e)
    assert "off" in skill.look_with_camera({})
    assert "Room watch on" in skill.camera_settings({"action": "watch_on"})
    assert skill.camera_settings({"action": "nudge", "minutes": 0}) == "Break nudges off, sir."


def test_phone_away_uses_camera(monkeypatch):
    from skills import camera as skill, phone
    import ui_events
    monkeypatch.setattr(ui_events, "last_you", 0)
    monkeypatch.setattr(skill, "recently_seen", lambda s: True)
    assert phone.away() is False
    monkeypatch.setattr(skill, "recently_seen", lambda s: False)
    assert phone.away() is True


def test_phone_api_camera_snap():
    import http.client
    import phone_api
    srv = phone_api.start({"PHONE_TOKEN": "t"}, os.devnull, lambda t: "", lambda *a: None, port=0,
                          camera=lambda tok: b"\xff\xd8jpeg" if tok == "pair" else None)
    try:
        port = srv.server_address[1]
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", "/camera/snap", headers={"X-Hub-Token": "pair"})
        r = c.getresponse()
        assert r.status == 200 and r.read() == b"\xff\xd8jpeg"
        c.request("GET", "/camera/snap", headers={"X-Hub-Token": "nope"})
        r = c.getresponse()
        r.read()
        assert r.status == 404
    finally:
        srv.shutdown()


def test_show_and_preview_commands():
    c = camera.command
    assert c("show me the camera") == "show"
    assert c("what does the camera see") == "show"
    assert c("send me a picture from the camera") == "show"
    assert c("turn on camera preview") == "preview_on"
    assert c("camera preview off") == "preview_off"


def test_preview_on_until_turned_off(tmp_path):
    e, clock = make_eye(tmp_path)
    assert camera.Settings(str(tmp_path)).get("preview") is True
    assert "off" in e.set_preview(False).lower() and e.live() is None
    assert camera.Settings(str(tmp_path)).get("preview") is False
    e.set_preview(True)
    e.turn(False)
    assert e.live() is None  # camera off beats preview on


def test_phone_api_live_preview_needs_phone_token():
    import http.client
    import json as _json
    import phone_api
    state = {"on": False}
    srv = phone_api.start({"PHONE_TOKEN": "t"}, os.devnull, lambda t: "", lambda *a: None, port=0,
                          camera_live=lambda: b"\xff\xd8live" if state["on"] else None,
                          camera_preview=lambda d: state.update(on=d.get("on")) or "ok")
    try:
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)

        def get(headers):
            c.request("GET", "/camera/live.jpg", headers=headers)
            r = c.getresponse()
            return r.status, r.read()

        assert get({})[0] == 401
        assert get({"Authorization": "Bearer t"})[0] == 403  # preview off
        c.request("POST", "/camera/preview", body=_json.dumps({"on": True}),
                  headers={"Authorization": "Bearer t", "Content-Type": "application/json"})
        r = c.getresponse()
        assert r.status == 200 and _json.loads(r.read())["ok"]
        assert get({"Authorization": "Bearer t"}) == (200, b"\xff\xd8live")
        c.request("GET", "/camera.html")
        r = c.getresponse()
        assert r.status == 200 and b"live.jpg" in r.read()
    finally:
        srv.shutdown()


def test_pc_show_sends_to_phone(monkeypatch):
    from skills import camera as skill
    sent = []
    monkeypatch.setattr(skill, "_picture", lambda: (b"\xff\xd8pic", "hub"))
    monkeypatch.setattr(skill, "_alert", lambda pic, why: sent.append(pic))
    assert "Sent" in skill.camera_settings({"action": "show"}) and sent == [b"\xff\xd8pic"]


def test_loose_hub_matching():
    c = lambda t: camera.command(t, loose=True)  # noqa: E731
    assert c("Hikari what’s this") == "look"
    assert c("whats this thing") == "look"
    assert c("hey hikari can you see this") == "look"
    assert c("what is that I'm holding up") == "look"
    assert c("look at this for me") == "look"
    assert c("what does this say") == "read"
    assert c("can you help me with my homework") == "homework"
    assert c("use the camera") == "status"
    assert c("what can the camera see right now") == "show"
    assert c("show me what the webcam sees") == "show"
    assert c("send me a pic from the cam") == "show"
    assert c("turn the camera off please") == "off"
    assert c("put the room watch on") == "watch_on"
    assert c("what's this song") is None
    assert c("what's the weather") is None


class FakePC:
    def __init__(self, up):
        self._up = up

    def up(self):
        return self._up


def hub_with_eye(tmp_path, pic, pc_up=False, monkeypatch=None):
    import nano_hub
    h = nano_hub.Hub.__new__(nano_hub.Hub)
    h.tools, h.camera_dev, h.pc = [], 0, FakePC(pc_up)
    h.eye, _ = make_eye(tmp_path)
    h.eye.snapshot = lambda *a: pic
    h.brain = type("B", (), {"keys": staticmethod(lambda: {"GEMINI_API_KEY": "g"})})()
    return nano_hub, h


def test_hub_uses_its_own_camera_first(tmp_path, monkeypatch):
    nano_hub, h = hub_with_eye(tmp_path, b"\xff\xd8pic")
    monkeypatch.setattr(camera, "cv2", object())
    monkeypatch.setattr(nano_hub, "online", lambda: True)
    monkeypatch.setattr(camera, "free_look", lambda pic, q, keys: "A mug.")
    assert h._camera_cmd("what's this") == "A mug."
    assert "Room watch on" in h._camera_cmd("room watch on")
    assert h._camera_cmd("turn on the lights") is None


def test_hub_hands_to_pc_only_when_it_cant_see(tmp_path, monkeypatch):
    nano_hub, h = hub_with_eye(tmp_path, None, pc_up=True)
    monkeypatch.setattr(camera, "cv2", object())
    assert h._camera_cmd("what's this") is None  # PC tries
    h.pc = FakePC(False)
    monkeypatch.setattr(camera, "diagnose", lambda dev: "There's no /dev/video device.")
    import nano_hub as nh
    monkeypatch.setattr(nh, "log", lambda *a: None)
    assert "no /dev/video" in h._camera_cmd("what's this")
    monkeypatch.setattr(camera, "cv2", None)
    assert "OpenCV" in h._camera_cmd("what's this")


def test_camera_check_commands():
    assert camera.command("camera check") == "check"
    assert camera.command("Hikari, test the camera") == "check"
    assert camera.command("why isn't the camera working", loose=True) == "check"
    assert camera.command("the camera doesn't turn on", loose=True) == "check"
    assert camera.command("turn the camera off please", loose=True) == "off"


def test_diagnose_says_why(monkeypatch):
    monkeypatch.setattr(camera, "cv2", None)
    d = camera.diagnose(0, listdir=lambda p: ["tty0"])
    assert "OpenCV isn't installed" in d and ("no /dev/video" in d or os.name == "nt")
    monkeypatch.setattr(camera, "cv2", type("CV", (), {"__version__": "4.8.1"})())
    d = camera.diagnose(0, opener=lambda dev: None, listdir=lambda p: ["video0"], access=lambda p, m: False)
    if os.name != "nt":
        assert "video group" in d
    assert "failed" in d
    d = camera.diagnose(0, opener=lambda dev: FakeCap([blank()]), listdir=lambda p: ["video0"],
                        access=lambda p, m: True)
    assert "works: 160x120" in d


def test_install_opencv_runs_pip_once(monkeypatch):
    monkeypatch.setattr(camera, "cv2", None)
    monkeypatch.setattr(camera, "load_cv2", lambda: False)
    ran = []
    ok = camera.install_opencv("/venv/python", log=lambda *a: None,
                               run=lambda cmd, **kw: ran.append(cmd) or type("R", (), {"returncode": 0})())
    assert ok is False and ran[0][:4] == ["/venv/python", "-m", "pip", "install"]


def test_hub_live_says_why(tmp_path, monkeypatch):
    nano_hub, h = hub_with_eye(tmp_path, None)
    monkeypatch.setattr(nano_hub, "log", lambda *a: None)
    monkeypatch.setattr(camera, "diagnose", lambda dev: "There's no /dev/video device.")
    assert "isn't open yet" in h._camera_live()  # the preview never probes devices itself
    assert "no /dev/video" in h._camera_cmd("check the camera")
    h.eye.set_preview(False)
    assert "Preview is off" in h._camera_live()


def test_open_device_tries_v4l2_formats_and_other_nodes(monkeypatch):
    if os.name == "nt":
        return
    seen = []

    class Cap:
        def __init__(self, target, backend=None):
            self.target, self.backend, self.fourcc = target, backend, None
            seen.append((target, backend))

        def isOpened(self):
            return self.target != "/dev/video0"  # video0 is a metadata node

        def set(self, prop, val):
            if prop == "FOURCC":
                self.fourcc = val

        def read(self):
            ok = self.target == "/dev/video1" and self.fourcc is None  # only YUYV works
            return (ok, blank() if ok else None)

        def release(self):
            pass

    fake = type("CV", (), {"CAP_V4L2": 200, "CAP_PROP_FOURCC": "FOURCC", "CAP_PROP_FRAME_WIDTH": "W",
                           "CAP_PROP_FRAME_HEIGHT": "H", "VideoCapture": Cap,
                           "VideoWriter_fourcc": staticmethod(lambda *c: "".join(c))})
    monkeypatch.setattr(camera, "cv2", fake)
    monkeypatch.setattr(camera.time, "sleep", lambda s: None)
    cap = camera.open_device(0, listdir=lambda p: ["video0", "video1", "tty1"])
    assert cap is not None and cap.target == "/dev/video1" and cap.fourcc is None
    assert camera.LAST_OPEN["used"] == "/dev/video1 V4L2"
    assert any("video0" in t and "won't open" in t for t in camera.LAST_OPEN["tries"])


def test_snapshot_never_opens_twice_while_the_loop_has_it(tmp_path):
    opened = []
    e, clock = make_eye(tmp_path, opener=lambda d: opened.append(d))
    e.cap = FakeCap([])
    e.frame, e.last_frame_at = None, -1e9
    assert e.snapshot() is None and opened == []


def test_hub_camera_page_switches(tmp_path, monkeypatch):
    nano_hub, h = hub_with_eye(tmp_path, None)
    assert "overlay off" in h._camera_switch({"overlay": False}).lower()
    assert h.eye.settings.get("overlay") is False
    h._camera_switch({"on": False})
    assert h.eye.settings.get("preview") is False


def test_live_uses_the_loops_frame_and_speeds_it_up(tmp_path):
    e, clock = make_eye(tmp_path, opener=lambda d: None)
    e.cap = FakeCap([])
    e.step(blank(), clock[0])
    e.live()
    assert e.viewing_until > clock[0]


def test_loop_survives_a_bad_frame_and_goes_safe(tmp_path):
    logs = []
    e = camera.Eye(str(tmp_path), log=logs.append, opener=lambda d: FakeCap([blank(), blank(), blank()]))
    e.detectors = []

    def boom(frame, now=None):
        raise ValueError("bad frame")

    e.step = boom
    sleeps = []

    def sleep(s):
        sleeps.append(s)
        if len(sleeps) >= 3:
            raise StopIteration

    try:
        e.loop(sleep=sleep)
    except StopIteration:
        pass
    assert "bad frame" in e.error() and any("bad frame" in str(x) for x in logs)
    assert len(sleeps) >= 2  # kept going
    assert "safe mode" in e.status() or "OpenCV" in e.status()


def test_live_never_raises(tmp_path, monkeypatch):
    e, clock = make_eye(tmp_path)
    e.cap = FakeCap([])
    e.step(blank(), clock[0])
    monkeypatch.setattr(camera, "jpeg", lambda *a: 1 / 0)
    assert e.live() is None and "preview failed" in e.error()


def test_head_and_body_are_not_a_hand():
    zones = camera.body_zones([(0.4, 0.6, 0.2, 0.5)])
    m = camera.Motion()
    m.feed(camera.small_gray(blank()))
    head = blank()
    head[30:60, 70:90] = 255   # head moving (x 0.44-0.56)
    m.feed(camera.small_gray(blank()), zones)
    share, x = m.feed(camera.small_gray(head), zones)
    assert share > 0 and x is None  # moved, but only inside his head/body zone
    both = head.copy()
    both[10:40, 130:150] = 255  # a hand out to the side
    share, x = m.feed(camera.small_gray(both), zones)
    assert x is not None and x > 0.8


def test_hand_above_the_head_still_counts():
    z = camera.body_zones([(0.4, 0.6, 0.4, 0.7)])[0]
    assert z[2] > 0.3 and z[3] == 1.0  # the zone starts just above the head: above that is free


def test_open_device_prefers_the_node_that_worked_and_skips_missing(monkeypatch):
    if os.name == "nt":
        return
    tried = []

    class Cap:
        def __init__(self, target, backend=None):
            self.target = target
            tried.append(target)

        def isOpened(self):
            return self.target == "/dev/video3"

        def set(self, *a):
            pass

        def read(self):
            return True, blank()

        def release(self):
            pass

    fake = type("CV", (), {"CAP_V4L2": 200, "CAP_PROP_FOURCC": 1, "CAP_PROP_FRAME_WIDTH": 2,
                           "CAP_PROP_FRAME_HEIGHT": 3, "VideoCapture": Cap,
                           "VideoWriter_fourcc": staticmethod(lambda *c: 0)})
    monkeypatch.setattr(camera, "cv2", fake)
    cap = camera.open_device(0, listdir=lambda p: ["video3"], prefer="/dev/video3")
    assert cap.target == "/dev/video3" and tried == ["/dev/video3"]  # no /dev/video0 (not there), no index opens
    assert camera.LAST_OPEN["path"] == "/dev/video3"


def test_eye_remembers_the_working_node_and_backs_off(tmp_path):
    calls = []

    def opener(dev, prefer=""):
        calls.append(prefer)
        camera.LAST_OPEN["path"] = "/dev/video3"
        return None if len(calls) < 3 else FakeCap([blank()])

    e = camera.Eye(str(tmp_path), log=lambda *a: None, opener=opener)
    e.detectors = []
    naps = []

    def sleep(s):
        naps.append(s)
        if len(naps) >= 4:
            raise StopIteration

    try:
        e.loop(sleep=sleep)
    except StopIteration:
        pass
    assert naps[:2] == [5, 10]  # backs off, no tight retry loop
    assert camera.Settings(str(tmp_path)).get("device") == "/dev/video3"


def test_preview_never_opens_the_camera_itself(tmp_path):
    opened = []
    e, clock = make_eye(tmp_path, opener=lambda d: opened.append(d))
    assert e.live() is None and opened == [] and e.wake.is_set()


def test_usb_of_and_reset(tmp_path):
    if os.name == "nt":
        return
    usbdev = tmp_path / "usb1" / "1-2"
    iface = usbdev / "1-2:1.0"
    (iface / "video4linux").mkdir(parents=True)
    (usbdev / "busnum").write_text("1\n")
    (usbdev / "devnum").write_text("7\n")
    sysv = tmp_path / "video4linux" / "video3"
    sysv.mkdir(parents=True)
    os.symlink(str(iface), str(sysv / "device"))
    assert camera.usb_of("/dev/video3", sys_root=str(tmp_path / "video4linux")) == "/dev/bus/usb/001/007"
    calls = []
    real_usb_of = camera.usb_of
    try:
        camera.usb_of = lambda v: "/dev/bus/usb/001/007"
        fd = os.open(os.devnull, os.O_WRONLY)
        ok = camera.usb_reset("/dev/video3", log=lambda *a: None, ioctl=lambda f, req, arg: calls.append(req),
                              opener=lambda p, m: os.dup(fd))
        os.close(fd)
    finally:
        camera.usb_of = real_usb_of
    assert ok and calls == [camera.USBDEVFS_RESET]


def test_stuck_camera_gets_a_usb_reset(tmp_path):
    resets = []
    caps = [FakeCap([None] * 12), FakeCap([blank()])]

    def opener(dev, prefer=""):
        camera.LAST_OPEN["path"] = "/dev/video3"
        return caps.pop(0) if caps else None

    e = camera.Eye(str(tmp_path), log=lambda *a: None, opener=opener,
                   resetter=lambda node, log: resets.append(node) or True)
    e.detectors = []
    for c in caps[:1]:
        c.read = (lambda c=c: (False, None))
    n = [0]

    def sleep(s):
        n[0] += 1
        if n[0] > 40:
            raise StopIteration

    try:
        e.loop(sleep=sleep)
    except StopIteration:
        pass
    assert resets and set(resets) == {"/dev/video3"} and e.resets >= 1


def test_eye_close_lets_go(tmp_path):
    e, clock = make_eye(tmp_path)
    cap = FakeCap([])
    e.cap = cap
    e.close()
    assert cap.released and e.cap is None


def test_gpu_helper_is_python_36():
    with open(os.path.join(ROOT, "hub", "gpu_vision.py"), encoding="utf-8") as f:
        ast.parse(f.read(), feature_version=(3, 6))


def open_hand(cx=0.7, cy=0.4, curled=()):
    kp = {"palm": [cx, cy + 0.1]}
    for i, f in enumerate(camera.FINGERS):
        x = cx - 0.08 + 0.04 * i
        for j in range(1, 5):
            reach = 0.03 * j if f not in curled else (0.03 * j if j < 3 else 0.03 * (5 - j))
            kp["{}_{}".format(f, j)] = [x, cy + 0.08 - reach]
    return kp


def test_hand_from_gpu_keypoints_counts_straight_fingers():
    box, n = camera.hand_from_kp(open_hand())
    assert n == 5 and box[0] < 0.7 < box[1]
    assert camera.hand_from_kp(open_hand(curled=("index_finger", "middle_finger", "ring_finger")))[1] == 2
    assert camera.hand_from_kp({"palm": [0.5, 0.5]}) is None


def test_head_from_gpu_body():
    h = camera.head_from_kp({"nose": [0.5, 0.3], "left_eye": [0.52, 0.28], "right_eye": [0.48, 0.28],
                             "left_shoulder": [0.6, 0.5], "right_shoulder": [0.4, 0.5]})
    assert h[0] < 0.5 < h[1] and h[2] < 0.3 < h[3]
    assert camera.head_from_kp({"left_wrist": [0.1, 0.1]}) is None


class FakeGpu:
    def __init__(self):
        self.calls, self.ms, self.why = [], 50, "working"

    def live(self):
        return True

    def look(self, frame, hands=False):
        self.calls.append(hands)
        body = {"kp": {"nose": [0.4, 0.3], "left_eye": [0.42, 0.28], "neck": [0.4, 0.45],
                       "left_shoulder": [0.5, 0.5], "right_shoulder": [0.3, 0.5]}}
        return {"people": [body], "hands": [{"kp": open_hand()}] if hands else [], "ms": 50}


def test_gpu_skeleton_drives_presence_and_hand_control(tmp_path):
    fired = []
    e, clock = make_eye(tmp_path, gpu=FakeGpu(), on_wave=fired.append)
    e.step(blank(), clock[0])
    assert e.seen() and e.heads and e.people  # a still person counts (no motion needed)
    e.set_wave(True)
    e.viewing_until = clock[0] + 100  # page open: fast mode
    for i in range(25):
        clock[0] += 0.1
        e.step(blank(), clock[0])
    assert e.gpu.calls[-1] is True and len(fired) == 1 and "5 fingers" in fired[0]
    s = e.stats()
    assert s["backend"].startswith("GPU") and s["counts"]["gestures"] == 1 and "held" in s["last_gesture"]
    assert s["size"] == "160x120" and s["fps"] > 5


def test_no_gpu_helper_falls_back_quietly(tmp_path):
    g = camera.GpuVision(path=os.path.join(str(tmp_path), "none.sock"))
    assert g.look(blank()) is None and not g.live()
    e, clock = make_eye(tmp_path, gpu=g)
    e.step(blank(), clock[0])
    assert e.stats()["backend"] == "OpenCV (CPU)"


def test_sensitivity_and_reset_switches(tmp_path, monkeypatch):
    nano_hub, h = hub_with_eye(tmp_path, None)
    assert "high" in h._camera_switch({"sensitivity": "high"})
    assert h.eye.settings.get("sensitivity") == "high"
    h._camera_switch({"gesture": True, "watch": "always"})
    assert h.eye.settings.get("gesture") is True and h.eye.settings.get("watch") == "always"
    h._camera_switch({"reset": True})
    assert h.eye.reset_asked
    st = h._camera_stats()
    assert st["settings"]["sensitivity"] == "high" and "counts" in st


def test_phone_api_camera_stats():
    import http.client
    import phone_api
    srv = phone_api.start({"PHONE_TOKEN": "t"}, os.devnull, lambda t: "", lambda *a: None, port=0,
                          camera_stats=lambda: {"fps": 12})
    try:
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
        c.request("GET", "/camera/stats")
        r = c.getresponse()
        assert r.status == 401 and r.read()
        c.request("GET", "/camera/stats", headers={"Authorization": "Bearer t"})
        r = c.getresponse()
        assert r.status == 200 and json.loads(r.read()) == {"fps": 12}
        c.request("GET", "/app.css")
        r = c.getresponse()
        assert r.status == 200 and b"--accent" in r.read()
    finally:
        srv.shutdown()


def test_gpu_status_says_why(tmp_path):
    p = os.path.join(str(tmp_path), "st")
    assert "not installed" in camera.gpu_status(p)
    open(p, "w").write("building: compiling, about 45-90 min (started 05:20)\n")
    assert camera.gpu_status(p) == "pose helper building: compiling, about 45-90 min (started 05:20)"
    open(p, "w").write("ready\n")
    assert "not running" in camera.gpu_status(p)


def test_mirror_by_default_and_flip(tmp_path):
    f = blank()
    f[:, :10] = 255  # bright stripe on the left
    e, clock = make_eye(tmp_path)
    e.step(f, clock[0])
    assert e.frame[:, -10:].min() == 255 and e.frame[:, :10].max() == 0  # mirrored: stripe on the right
    nano_hub, h = hub_with_eye(tmp_path, None)
    assert "upside down" in h._camera_switch({"mirror": False, "flip": True})
    g = blank()
    g[:10] = 255  # stripe on top
    out = camera.orient(g, False, True)
    assert out[-10:].min() == 255 and out[:10].max() == 0
    assert camera.orient(g) is g


def test_gpu_runs_in_its_own_thread(tmp_path):
    import threading
    import time as _t

    class SlowGpu(FakeGpu):
        def look(self, frame, hands=False):
            _t.sleep(0.05)
            return FakeGpu.look(self, frame, hands)

    e = camera.Eye(str(tmp_path), log=lambda *a: None, gpu=SlowGpu())
    e.detectors = []
    e.gpu_async = True
    threading.Thread(target=e.gpu_loop, daemon=True).start()
    e.viewing_until = _t.time() + 100
    t0 = _t.time()
    for _ in range(30):
        e.step(blank())
        _t.sleep(0.01)
    assert _t.time() - t0 < 1.0  # 30 frames never waited for the 50 ms GPU looks
    assert e.skel is not None and e.pose_fps > 0 and e.stats()["lag_ms"] is not None


def test_overlay_skeleton_survives_a_slow_gpu_and_says_why_when_its_down(tmp_path):
    e, clock = make_eye(tmp_path, gpu=FakeGpu())
    e.step(blank(), clock[0])
    assert e.overlay_skeleton(clock[0])[0] is not None
    e.pose_lag = 1.2  # busy Nano: poses come back late; the last one stays up to 2x the lag
    assert e.overlay_skeleton(clock[0] + 2.0)[0] is not None
    skel, note = e.overlay_skeleton(clock[0] + 3.5)
    assert skel is None and "late" in note
    e.gpu.live = lambda: False
    e.gpu.why = "pose helper installed but not running"
    skel, note = e.overlay_skeleton(clock[0] + 3.5)
    assert skel is None and "not running" in note
    e2, c2 = make_eye(tmp_path)  # no GPU at all (PC): nothing to say
    assert e2.overlay_skeleton(c2[0]) == (None, "")


def test_power_saving_keeps_the_skeleton_and_lifts(tmp_path):
    """Dec 17: the power guard re-armed the error safe mode every minute, so the skeleton never came back."""
    e, clock = make_eye(tmp_path, gpu=FakeGpu())
    e.step(blank(), clock[0])
    e.eco(900, "input 4.70 V")
    assert e.safe_until < clock[0]  # eco is not the error safe mode: the overlay still draws
    skel, note = e.overlay_skeleton(clock[0] + 2.5)
    assert skel is not None and "power saving" in note
    assert e.stats()["eco"]
    e.eco(0)
    assert not e.in_eco() and e.overlay_skeleton(clock[0])[1] == ""


def test_safe_mode_is_short_and_grows_only_while_errors_keep_coming(tmp_path):
    e, clock = make_eye(tmp_path)
    e.fail("frame", ValueError("x"))
    assert e.safe_until - clock[0] == 60
    clock[0] += 30
    e.fail("frame", ValueError("x"))
    assert e.safe_until - clock[0] == 120
    clock[0] += 2000  # a quiet spell: back to 60 s
    e.fail("frame", ValueError("x"))
    assert e.safe_until - clock[0] == 60


def test_stuck_gpu_job_is_dropped_and_the_thread_restarted(tmp_path):
    e, clock = make_eye(tmp_path, gpu=FakeGpu())
    started = []
    e._gpu_thread = lambda why="": started.append(why)
    e.gpu_async, e.viewing_until = True, clock[0] + 100
    e.gpu_job = (blank(), False, clock[0] - camera.GPU_STUCK - 1)  # left behind by a dead thread
    e.step(blank(), clock[0])
    assert started and "stuck" in started[0]
    assert e.gpu_job is not None and e.gpu_job[2] == clock[0]  # a fresh job went out


def test_gpu_client_rests_briefly_then_longer(tmp_path):
    import time as _t
    g = camera.GpuVision(path=os.path.join(str(tmp_path), "none.sock"))
    g._drop("timeout")
    first = g.down_until - _t.time()
    g._drop("timeout")
    g._drop("timeout")
    assert first <= 3.1 and g.down_until - _t.time() > 10


def test_gesture_held_still_is_seen_without_preview_or_motion(tmp_path):
    """Dec 18 'gestures dont work': hands were only looked for after a big move or with the preview open,
    so an open hand held still never fired. With hand control on and him in view, hands are watched ~4x/s."""
    fired = []
    e, clock = make_eye(tmp_path, gpu=FakeGpu(), on_wave=fired.append)
    e.step(blank(), clock[0])
    e.set_wave(True)
    for i in range(12):  # 3 s, no motion, no preview
        clock[0] += camera.HAND_WATCH_EVERY
        e.step(blank(), clock[0])
    assert e.hand_watch and True in e.gpu.calls and len(fired) == 1


def test_no_hand_watch_when_gestures_off(tmp_path):
    e, clock = make_eye(tmp_path, gpu=FakeGpu())
    for i in range(12):
        clock[0] += camera.HAND_WATCH_EVERY
        e.step(blank(), clock[0])
    assert not e.hand_watch and True not in e.gpu.calls and len(e.gpu.calls) == 1


@pytest.mark.skipif(not hasattr(socket, "AF_UNIX") or camera.cv2 is None, reason="needs AF_UNIX + OpenCV")
def test_gpu_client_waits_for_the_hand_model_to_load(tmp_path, monkeypatch):
    """The first hand look loads the hand model (seconds): the client used to give up after 1 s."""
    import json
    import threading
    path = os.path.join(str(tmp_path), "v.sock")
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    srv.listen(1)

    def serve():
        conn, _ = srv.accept()
        f = conn.makefile("rb")
        for _ in range(2):
            head = json.loads(f.readline())
            f.read(head["w"] * head["h"] * 3)
            if head.get("hands"):
                time.sleep(0.6)  # "loading the hand model"
            conn.sendall((json.dumps({"people": [], "hands": [], "ms": 1}) + "\n").encode())
        conn.close()
    threading.Thread(target=serve, daemon=True).start()
    monkeypatch.setattr(camera, "HAND_LOAD_TIMEOUT", 3.0)
    g = camera.GpuVision(path=path, timeout=0.2)
    assert g.look(blank()) is not None
    assert g.look(blank(), hands=True) is not None and g.hands_ok_at > 0
    srv.close()


def nvidia_hand(curled=(), drop=()):
    """A hand as NVIDIA's resnet18-hand names it: _1 = fingertip ... _4 = knuckle, palm = the wrist. Joint
    distances from the wrist are a real hand's (cm)."""
    reach = {"thumb": (4, 8, 11, 14), "index_finger": (9.5, 14, 16.5, 18.5), "middle_finger": (9.5, 14.5, 17.5, 19.5),
             "ring_finger": (9, 13.5, 16, 18), "baby_finger": (8.5, 11.8, 13.8, 15.6)}
    kp = {"palm": [0.7, 0.7]}
    for i, f in enumerate(camera.FINGERS):
        for j, r in enumerate(reach[f]):  # knuckle to tip
            if f in curled and j >= 2:
                r = reach[f][1] - 2.5 * (j - 1)
            a = 0.35 * (i - 2)
            kp["{}_{}".format(f, 4 - j)] = [0.7 + 0.015 * r * np.sin(a), 0.7 - 0.015 * r * np.cos(a)]
    return {k: v for k, v in kp.items() if k not in drop}


def test_nvidia_hand_points_are_renamed_so_an_open_palm_counts():
    """Dec 21 'open palm doesn't work': the model counts joints from the tip, we read them from the knuckle."""
    assert camera.hand_from_kp(nvidia_hand())[1] < 4  # unswapped: never an open hand
    assert camera.hand_from_kp(camera.tips_last(nvidia_hand()))[1] == 5
    assert camera.hand_from_kp(camera.tips_last(nvidia_hand(drop=("index_finger_1",))))[1] == 5  # tip missed
    fist = camera.tips_last(nvidia_hand(curled=camera.FINGERS))
    assert camera.hand_from_kp(fist)[1] == 0
    import camera_kit
    assert camera_kit.gesture_from_kp(camera.tips_last(nvidia_hand())) == "open"
    peace = nvidia_hand(curled=("thumb", "ring_finger", "baby_finger"))
    assert camera_kit.gesture_from_kp(camera.tips_last(peace)) == "peace"


@pytest.mark.skipif(not hasattr(socket, "AF_UNIX") or camera.cv2 is None, reason="needs AF_UNIX + OpenCV")
def test_open_palm_triggers_from_the_helpers_real_answer(tmp_path):
    """Helper socket -> GpuVision -> Eye -> on_wave, with the joint names the model really uses."""
    import threading
    path = os.path.join(str(tmp_path), "v.sock")
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    srv.listen(1)

    def serve():
        conn, _ = srv.accept()
        f = conn.makefile("rb")
        while True:
            line = f.readline()
            if not line:
                return
            head = json.loads(line)
            f.read(head["w"] * head["h"] * 3)
            res = {"people": [{"kp": {"nose": [0.4, 0.3], "left_eye": [0.42, 0.28], "neck": [0.4, 0.45]}}],
                   "hands": [{"kp": nvidia_hand()}] if head["hands"] else [], "ms": 1}
            conn.sendall((json.dumps(res) + "\n").encode())
    threading.Thread(target=serve, daemon=True).start()
    fired = []
    e, clock = make_eye(tmp_path, gpu=camera.GpuVision(path=path, timeout=5), on_wave=fired.append)
    e.step(blank(), clock[0])
    e.set_wave(True)
    for _ in range(12):
        clock[0] += camera.HAND_WATCH_EVERY
        e.step(blank(), clock[0])
    srv.close()
    assert len(fired) == 1 and "5 fingers" in fired[0]


def test_rejected_hand_says_why_without_flooding(tmp_path):
    class Fist(FakeGpu):
        def look(self, frame, hands=False):
            res = FakeGpu.look(self, frame, hands)
            res["hands"] = [{"kp": open_hand(curled=("index_finger", "middle_finger"))}] if hands else []
            return res
    logs = []
    e, clock = make_eye(tmp_path, gpu=Fist())
    e.log = logs.append
    e.step(blank(), clock[0])
    e.set_wave(True)
    for _ in range(80):  # 20 s
        clock[0] += camera.HAND_WATCH_EVERY
        e.step(blank(), clock[0])
    said = [t for t in logs if "no trigger" in t]
    assert len(said) == 1 and "only 3 straight" in said[0] and "index no" in said[0]
    assert "only 3" in e.stats()["hand_why"]


def test_a_hand_look_loading_its_model_is_not_stuck(tmp_path):
    e, clock = make_eye(tmp_path, gpu=FakeGpu())
    started = []
    e._gpu_thread = lambda why="": started.append(why)
    e.gpu_async, e.viewing_until = True, clock[0] + 100
    e.gpu_job = (blank(), True, clock[0] - camera.GPU_STUCK - 1)
    e.step(blank(), clock[0])
    assert not started
