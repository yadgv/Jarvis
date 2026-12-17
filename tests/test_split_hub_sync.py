"""Split hub (HUB_ROLE camera/ai): the desk sensor, the phone and the Govee light across the two Nanos."""
import importlib.util
import os
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


nano = _load("nano_hub")


class _Helper:
    state = {"token": "t"}


def _hub(tmp_path, role):
    hub = nano.Hub.__new__(nano.Hub)
    hub.role, hub.helper = role, _Helper()
    hub.desk = nano.presence.Desk(str(tmp_path))
    hub.phone = nano.phone_presence.PhonePresence(str(tmp_path))
    return hub


def test_ai_nano_feeds_desk_readings(tmp_path):
    hub = _hub(tmp_path, "ai")
    r = hub._from_peer("t", {"desk": [{"state": 1, "move_cm": 30, "dist_cm": 30, "junk": "x"}, "bad"]})
    assert r == {"ok": True}
    assert hub.desk.presence.present() is True


def test_wrong_token_refused(tmp_path):
    assert _hub(tmp_path, "ai")._from_peer("nope", {"desk": [{"state": 1}]}) is None


def test_camera_nano_takes_phone_state_quietly(tmp_path):
    hub = _hub(tmp_path, "camera")
    moved = []
    hub.phone.on_change = lambda *a: moved.append(a)
    hub._from_peer("t", {"phone": "away"})
    assert hub.phone.away() and not moved  # no second lights-off on this board


def test_camera_nano_desk_logic_waits_while_ai_nano_takes_it(tmp_path, monkeypatch):
    hub = _hub(tmp_path, "camera")
    ticks, sent = [], threading.Event()
    hub.desk.tick = lambda now=None: ticks.append(1)

    def peer(body, timeout=None):
        sent.set()
        return {"ok": True}
    hub._peer = peer
    hub._desk_to_peer()
    hub.desk.tick()
    assert ticks == [1]  # nothing sent yet: runs here
    hub.desk.feed([{"state": 1, "move_cm": 30}])
    assert sent.wait(3)
    time.sleep(0.1)
    hub.desk.tick()
    assert ticks == [1]  # the AI Nano has it


def test_phone_probe_used(tmp_path):
    pp = nano.phone_presence.PhonePresence(str(tmp_path), keys=lambda: {"PHONE_IP": "192.168.1.5"})
    pp.probe = lambda ip, mac, run: True
    assert pp.check() is True
