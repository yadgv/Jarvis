"""Projector + desk hand tracking on the room hub (hub/hub_projector.py, projector/desk/eye.py),
and PC Hikari sending projector tools there (PROJECTOR_ON_HUB). No camera, GPU or window needed."""
import json
import os
import sys
import threading
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "hub")]
import hub_projector  # noqa: E402
import phone_api  # noqa: E402
from projector import display  # noqa: E402
from projector.desk import eye as de  # noqa: E402
from projector.desk.tracker import DeskTracker  # noqa: E402


def _hand(open_hand=True, pinch=False, drop=()):
    """A poseNet hand, palm at the bottom, fingers pointing up (y down)."""
    kp = {"palm": (0.5, 0.8)}
    for i, f in enumerate(("thumb", "index_finger", "middle_finger", "ring_finger", "baby_finger")):
        x = 0.38 + 0.06 * i
        for j in range(1, 5):
            reach = j if (open_hand or f == "thumb") else min(j, 2) * 0.6
            kp["{}_{}".format(f, j)] = (x, 0.72 - 0.06 * reach)
    if pinch:
        kp["thumb_4"] = (kp["index_finger_4"][0] + 0.005, kp["index_finger_4"][1] + 0.005)
    for k in drop:
        kp.pop(k, None)
    return kp


class FakeGpu:
    def live(self):
        return True


class FakeEye:
    def __init__(self, gpu=True):
        self.t = 100.0
        self.frame, self.last_frame_at = None, -1e9
        self.skel, self.skel_at = None, -1e9
        self.gpu = FakeGpu() if gpu else None
        self.viewing_until = -1e9
        self.want_hands = None
        self.on, self.started = False, 0

    def clock(self):
        return self.t

    def is_on(self):
        return self.on

    def turn(self, on):
        self.on = on

    def start(self):
        self.started += 1


def test_hand_from_full_kp_counts_fingers_and_pinch():
    h = de.hand_from_kp(_hand())
    assert h is not None and h.lm is not None and h.fingers >= 4
    assert h.tip == _hand()["index_finger_4"]
    p = de.hand_from_kp(_hand(pinch=True))
    assert p.pinch is not None and p.pinch < 0.3


def test_hand_from_partial_kp_still_tracks():
    h = de.hand_from_kp(_hand(drop=("ring_finger_2", "baby_finger_1")))
    assert h is not None and h.lm is None and h.thumb is not None
    assert de.hand_from_kp({"index_finger_4": (0.1, 0.1)}) is None  # no palm
    assert de.hand_from_kp(_hand(drop=("index_finger_4", "index_finger_3"))) is None


def test_eye_source_returns_only_new_frames_and_keeps_eye_fast():
    eye = FakeEye()
    src = de.EyeSource(eye, wait=0.02)
    assert src.read() == (False, None)
    eye.frame, eye.last_frame_at = "f1", 100.0
    assert src.read() == (True, "f1")
    assert src.read() == (False, None)  # same frame again: wait for a new one
    assert eye.viewing_until > eye.t
    eye.frame, eye.last_frame_at = "f2", 100.1
    assert src.read() == (True, "f2")


def test_eye_hands_uses_fresh_gpu_points_else_fallback(monkeypatch):
    monkeypatch.setattr(de, "_cv2", lambda: None)  # his PC has OpenCV, CI does not
    eye = FakeEye()
    finder = de.EyeHands(eye, cv2=None)
    eye.skel, eye.skel_at = {"hands": [{"kp": _hand()}, {"kp": _hand(pinch=True)}]}, eye.t
    hands = finder.detect("frame", eye.t)
    assert len(hands) == 2 and finder.used == "gpu" and finder.name == "GPU hand points"
    eye.skel_at = eye.t - 5  # stale and no OpenCV: nothing (never old points)
    eye.gpu = None
    assert finder.detect("frame", eye.t) == [] and finder.name == "none"


def test_want_hands_always_while_on_and_keeps_old_hook():
    eye = FakeEye()
    eye.want_hands = lambda: True
    on = [False]
    de.want_hands(eye, lambda: on[0])
    assert eye.want_hands() is True
    on[0] = True
    assert eye.want_hands() == "always"


def test_tracker_runs_on_eye_hands():
    eye = FakeEye()
    tr = DeskTracker("/tmp", source=de.EyeSource(eye), finder=de.EyeHands(eye, cv2=None), post_to_core=False)
    eye.skel, eye.skel_at = {"hands": [{"kp": _hand()}]}, eye.t
    ev = tr.process("frame", t=1.0)
    assert any(e.kind == "hand_move" for e in ev)


def test_sole_screen_goes_full_screen():
    one = [(0, 0, 1920, 1080, True)]
    assert display.pick_monitor(0, one) is None
    display.SOLE_SCREEN[0] = True
    try:
        assert display.pick_monitor(0, one) == (0, 0, 1920, 1080)
    finally:
        display.SOLE_SCREEN[0] = False


def test_find_display_sets_display_and_xauthority(tmp_path):
    (tmp_path / ".Xauthority").write_text("x")
    env = {}
    assert hub_projector.find_display(env, uid=99999, home=str(tmp_path)) == ":0"
    assert env["XAUTHORITY"] == str(tmp_path / ".Xauthority")
    env = {"DISPLAY": ":1", "XAUTHORITY": "/x"}
    assert hub_projector.find_display(env) == ":1" and env["XAUTHORITY"] == "/x"


_FIND = hub_projector.find_display


def _undo():
    from projector import modes
    hub_projector.find_display = _FIND
    modes._registry.pop("desk", None)  # the hub's desk factory must not leak into other tests
    display.SOLE_SCREEN[0] = False
    os.environ.pop("HIKARI_HUB_SIDE", None)


def _ready_projector(eye=None):
    hub_projector.find_display = lambda: ":0"  # never touch this machine's DISPLAY in tests
    hp = hub_projector.HubProjector(eye or FakeEye(), "/tmp", log=lambda *a: None, pc_token=lambda: "tok")
    assert hp._ready(), hp.error
    calls = []
    runs = {n: (lambda n: lambda a: calls.append((n, a)) or "ok " + n)(n) for n in hub_projector.TOOLS}
    hp.skills = (hp.skills[0], hp.skills[1], runs)
    return hp, calls


def test_hub_voice_routes_projector_and_desk_sentences():
    eye = FakeEye()
    hp, calls = _ready_projector(eye)
    try:
        assert hp.handle("Hey Hikari, desk mode") == "ok projector_mode"
        assert calls[-1] == ("projector_mode", {"mode": "desk"}) and eye.on and eye.started == 1
        assert hp.handle("calibrate the desk") == "ok desk_control"
        assert hp.handle("turn off the projector") == "ok projector_mode"
        assert hp.handle("how long was I at my desk today") is None
        assert hp.handle("what's the weather") is None
    finally:
        _undo()


def test_from_pc_needs_the_pairing_token():
    hp, calls = _ready_projector()
    try:
        assert hp.from_pc("wrong", {"tool": "projector_mode", "args": {"mode": "wall"}}) is None
        assert hp.from_pc("tok", {"tool": "projector_mode", "args": {"mode": "wall"}}) == {"reply": "ok projector_mode"}
        assert "don't know" in hp.from_pc("tok", {"tool": "rm_rf"})["reply"]
    finally:
        _undo()


def test_phone_api_pc_route():
    got = []
    routes = {"PC POST /projector": lambda tok, body: got.append((tok, body)) or ({"reply": "hi"} if tok == "t" else None)}
    srv = phone_api._Server(("127.0.0.1", 0), phone_api.make_handler("phone", lambda t: "", lambda *a: None,
                                                                     routes=routes))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = "http://127.0.0.1:{}/projector".format(srv.server_address[1])

        def post(tok):
            req = urllib.request.Request(url, data=json.dumps({"tool": "x"}).encode(), headers={"X-Hub-Token": tok})
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, None
        assert post("t") == (200, {"reply": "hi"})
        assert post("bad")[0] == 401
        assert got[0] == ("t", {"tool": "x"})
    finally:
        srv.shutdown()


def test_pc_sends_projector_tools_to_the_hub(monkeypatch):
    import config
    import room_hub
    from skills import desk as sd
    from skills import projector as sp
    sent = []
    monkeypatch.setattr(config, "PROJECTOR_ON_HUB", True, raising=False)
    monkeypatch.delenv("HIKARI_HUB_SIDE", raising=False)
    monkeypatch.setattr(room_hub, "projector", lambda tool, args: sent.append((tool, args)) or "Desk mode, sir.")
    run = {s["name"]: s["run"] for s in sp.SKILLS + sd.SKILLS}
    assert run["projector_mode"]({"mode": "desk"}) == "Desk mode, sir."
    assert run["desk_control"]({"action": "status"}) == "Desk mode, sir."
    assert sent == [("projector_mode", {"mode": "desk"}), ("desk_control", {"action": "status"})]
    monkeypatch.setattr(room_hub, "projector", lambda tool, args: None)
    assert "room hub" in run["projector_mode"]({"mode": "wall"})
    monkeypatch.setattr(config, "PROJECTOR_ON_HUB", False, raising=False)
    assert "already off" in run["projector_mode"]({"mode": "off"})
