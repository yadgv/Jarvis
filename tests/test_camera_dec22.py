"""Dec 22 camera fixes: busy after an update, segfault on "camera off", stuck "starting", slow looks, sharper pictures."""
import os
import subprocess
import sys
import threading
import time

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "hub"))
import camera  # noqa: E402
import camera_kit  # noqa: E402

KEYS = {"GEMINI_API_KEY": "g", "GROQ_API_KEY": "q"}


def eye(tmp_path, **kw):
    e = camera.Eye(str(tmp_path), log=lambda *a: None, **kw)
    e.detectors = []
    return e


@pytest.mark.skipif(not os.path.isdir("/proc/self/fd"), reason="Linux only")
def test_restart_lets_go_of_the_webcam():
    code = ("import os, sys; sys.path.insert(0, {!r}); import updater\n"
            "fd = os.open('/dev/null', os.O_RDONLY); os.set_inheritable(fd, True)\n"
            "updater._close_on_exec()\n"
            "os.execv(sys.executable, [sys.executable, '-c', 'import os; print(os.path.exists(\"/proc/self/fd/%d\"))' % fd])"
            ).format(ROOT)
    # a high fd number, so the new Python can't have reused it
    code = code.replace("os.set_inheritable(fd, True)", "os.dup2(fd, 90, inheritable=True); fd = 90")
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip() == "False"


def test_camera_off_waits_for_the_read_in_progress(tmp_path):
    e = eye(tmp_path)
    state = {"reading": False, "bad": False}

    class Cap:
        def read(self):
            state["reading"] = True
            time.sleep(0.2)
            state["reading"] = False
            return True, np.zeros((120, 160, 3), np.uint8)

        def release(self):
            state["bad"] = state["reading"]

    e.cap = Cap()
    t = threading.Thread(target=e._read)
    t.start()
    time.sleep(0.05)
    e.turn(False)
    t.join()
    assert not state["bad"] and e._read() == (None, None)


def test_paused_says_why_instead_of_starting(tmp_path, monkeypatch):
    monkeypatch.setattr(camera, "cv2", object())
    e = eye(tmp_path, paused=lambda: True)
    assert "starting up" in e.status()

    def stop(s):
        raise StopIteration
    with pytest.raises(StopIteration):
        e.loop(sleep=stop)
    assert "call or camera app" in e.status() and "can't open" not in e.status()


def test_paused_snapshot_leaves_the_camera_alone(tmp_path):
    opened = []
    e = eye(tmp_path, paused=lambda: True, opener=lambda d: opened.append(d))
    assert e.snapshot() is None and opened == []


def test_big_frame_kept_for_reading_small_one_for_watching(tmp_path):
    pytest.importorskip("cv2")
    e = eye(tmp_path)
    e.cap = object()
    f = np.zeros((720, 960, 3), np.uint8)
    f[:, :480] = 255  # left half white
    e.step(f, 1000.0)
    assert e.frame.shape[:2] == (480, 640) and e.frame[0, 0, 0] == 0  # small, mirrored
    full = e.full_frame()
    assert full.shape[:2] == (720, 960) and full[0, 0, 0] == 255  # full size, reads the right way round
    e.step(np.zeros((480, 640, 3), np.uint8), 1001.0)
    assert e.big is None and e.full_frame().shape[:2] == (480, 640)


class R:
    def __init__(self, code, text):
        self.status_code, self.text = code, text

    def json(self):
        return {"choices": [{"message": {"content": self.text}}]}


def test_slow_model_is_overtaken_and_goes_last(monkeypatch):
    monkeypatch.setattr(camera, "_slow", {})
    gate = threading.Event()

    def post(url, json=None, **kw):
        if json["model"] == "gemini-flash-latest":
            gate.wait(5)
            raise OSError("timed out")
        return R(200, "A mug.")
    t0 = time.time()
    assert camera.free_look(b"x", "q", KEYS, post=post, hedge=0.05) == "A mug."
    assert time.time() - t0 < 2
    gate.set()
    for _ in range(100):
        if camera._slow:
            break
        time.sleep(0.02)
    assert camera.vision_targets(KEYS)[-1][2] == "gemini-flash-latest"


def test_all_models_failing_is_none(monkeypatch):
    monkeypatch.setattr(camera, "_slow", {})
    assert camera.free_look(b"x", "q", KEYS, post=lambda *a, **k: R(503, "")) is None


def test_desk_events_only_when_it_changes():
    import nano_hub
    h = nano_hub.Hub.__new__(nano_hub.Hub)
    for seen in (False, True, True, True, False, False):
        h._camera_presence(seen)
    assert [t for _, t in h._cam_events] == ["You came to the desk", "You left the desk"]


def test_pc_asks_the_room_camera_when_its_own_is_busy(monkeypatch, tmp_path):
    import room_hub
    from skills import camera as skill
    e = eye(tmp_path)
    monkeypatch.setattr(skill, "_eye", e)
    monkeypatch.setattr(skill, "_kit", camera_kit.Kit(str(tmp_path), e, log=lambda *a: None))
    asked = []
    monkeypatch.setattr(room_hub, "hub_camera", lambda t: asked.append(t) or "All good.")
    assert skill.camera_settings({"action": "status"}).startswith("Room camera: All good.")
    assert skill.camera_more({"request": "camera health"}).startswith("Room camera: All good.")
    assert skill.camera_more({"request": "scan this page"}) == "All good." and asked[-1] == "scan this page"


def test_hub_takes_camera_sentences_from_the_paired_pc_only():
    import nano_hub
    h = nano_hub.Hub.__new__(nano_hub.Hub)
    h.pc = type("P", (), {"state": {"token": "t"}})()
    h._camera_cmd = lambda text: "did " + text
    assert h._camera_from_pc("wrong", {"text": "x"}) is None
    assert h._camera_from_pc("t", {"text": "camera health"}) == {"reply": "did camera health"}


def test_health_of_a_closed_camera_is_one_sentence(tmp_path, monkeypatch):
    monkeypatch.setattr(camera, "cv2", type("CV", (), {"__version__": "4"}))
    e = eye(tmp_path)
    e.settings.set(on=False)
    h = camera_kit.Kit(str(tmp_path), e, log=lambda *a: None).health()
    assert h["spoken"] == e.status() and h["working"] is False


@pytest.mark.skipif(os.name == "nt", reason="Linux only")
def test_leftover_webcam_files_are_closed_before_the_first_open(tmp_path):
    for fd, target in ((1, "/dev/video0"), (7, "/dev/video0 (deleted)"), (9, "/dev/video2"), (11, "/dev/ttyTHS1")):
        os.symlink(target, str(tmp_path / str(fd)))
    closed = []
    assert camera.drop_leftover(str(tmp_path), closed.append) == 2 and sorted(closed) == [7, 9]


def test_half_seen_hand_is_not_a_sign():
    from test_camera_kit import _hand
    kp = _hand(("index_finger",))
    assert camera_kit.gesture_from_kp({k: v for k, v in kp.items() if not k.startswith("baby")}) == "point"
    seen = {k: v for k, v in kp.items() if k == "palm" or k.startswith("index")}
    assert camera_kit.gesture_from_kp(seen) is None  # was "point"
    assert camera_kit.gesture_from_kp({"palm": (0.5, 0.5), "thumb_2": (0.4, 0.4)}) is None  # was "fist"


def test_sign_lost_for_a_moment_does_not_fire_again():
    h = camera_kit.GestureHold(hold=0.5, gap=1)
    h.feed("point", 0)
    assert h.feed("point", 0.6) == "point"
    h.feed(None, 1.6)
    assert [h.feed("point", t) for t in (1.8, 2.4, 3.0)] == [None] * 3
    h.feed(None, 5.5)
    h.feed("point", 6)
    assert h.feed("point", 6.6) == "point"
