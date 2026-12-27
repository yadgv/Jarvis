"""Cable between the Nanos pulled and put back: the hub works again at once (hub/net_watch.py)."""
import importlib.util
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


nw = _load("net_watch")
nano = _load("nano_hub")


def _watch(cable, answers):
    back, logs = [], []
    w = nw.NetWatch(lambda: answers[0], back.append, logs.append, link=lambda: cable[0])
    return w, back, logs


def test_back_only_once_the_other_end_answers():
    cable, answers = [True], [True]
    w, back, logs = _watch(cable, answers)
    w.step(100)
    cable[0] = answers[0] = False
    w.step(102)
    w.step(104)
    cable[0] = True  # plugged in, but no address yet
    w.step(110)
    assert not back
    answers[0] = True
    w.step(112)
    w.step(114)
    assert back == [10]
    assert [x for x in logs if "unplugged" in x] and len(logs) == 2


def test_wifi_drop_with_the_cable_in_and_stuck_note():
    cable, answers = [True], [False]
    w, back, logs = _watch(cable, answers)
    for t in range(100, 200, 2):
        w.step(t)
    assert not back and sum("still nothing" in x for x in logs) == 1
    answers[0] = True
    w.step(200)
    assert back == [100]


def test_no_port_probes_rarely():
    calls = []
    w = nw.NetWatch(lambda: calls.append(1) or True, None, lambda *a: None, link=lambda: None)
    for t in range(100, 160, 2):
        w.step(t)
    assert len(calls) == 6  # every PROBE_EVERY (10 s), not at each 2 s look


def _hub(role="ai"):
    hub = nano.Hub.__new__(nano.Hub)
    hub.role = role

    class Box:
        pass
    hub.voice, hub.brain, hub.helper, hub.pc = Box(), Box(), Box(), Box()
    hub.voice.fish_failed_at, hub.voice.fish_fails, hub.brain.rest = 0, 0, {}
    return hub


def test_rests_from_the_drop_are_cleared():
    hub, now = _hub(), time.time()
    hub._peer_down = nano.phone_api.PROXY["down_until"] = hub.helper.down_until = now + 30
    hub.voice.fish_failed_at, hub.voice.fish_fails = now + 600, 5
    hub.brain.rest = {"dropped": now + 55, "quota": now + 280}
    hub._net_back(12)
    assert hub._peer_down == nano.phone_api.PROXY["down_until"] == hub.helper.down_until == 0
    assert hub.voice.fish_failed_at == 0 and hub.voice.fish_fails == 0
    assert list(hub.brain.rest) == ["quota"]


def test_fish_out_of_credits_stays_rested():
    hub, now = _hub(), time.time()
    hub.voice.fish_failed_at = now + 1700
    hub._net_back()
    assert hub.voice.fish_failed_at == now + 1700
