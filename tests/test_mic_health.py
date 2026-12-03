"""Dec 3 (Issues and fix plan A1/A2): one dead/deaf mic check for the PC and the hub."""
import importlib.util
import os

import mic_health

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_dead_needs_a_minute_of_pure_zeros():
    h = mic_health.MicHealth()
    assert all(h.chunk(0, 0.08) is None for _ in range(700))  # 56 s
    assert h.chunk(5, 0.08) is None  # any sound resets it
    kinds = [h.chunk(0, 0.08) for _ in range(760)]
    assert kinds.count("dead") == 1


def test_deaf_counts_only_empty_turns_in_a_row():
    h = mic_health.MicHealth()
    assert [h.turn(t) for t in ("you", ".", "", "what time is it")] == [None] * 4
    assert [h.turn(t) for t in ("you", " . ", "Thanks for watching!", "")] == [None, None, None, "deaf"]


def test_says_it_once_an_hour():
    now = [0.0]
    h = mic_health.MicHealth(clock=lambda: now[0])
    assert h.should_say("dead") and not h.should_say("dead") and h.should_say("deaf")
    now[0] = 3601
    assert h.should_say("dead")


def test_hub_resets_mic_and_says_so(monkeypatch):
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    nano = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nano)
    monkeypatch.setattr(nano.mic_health, "shared", mic_health.MicHealth())
    calls, said = [], []
    monkeypatch.setattr(nano, "pulse_devices", lambda: calls.append("unmute"))
    hub = nano.Hub.__new__(nano.Hub)
    hub.mic = type("M", (), {"device": "pulse", "proc": None, "open": lambda self: calls.append("open")})()
    hub.voice = type("V", (), {"say": lambda self, t: said.append(t)})()
    hub.mic_problem("dead")
    hub.mic_problem("dead")
    assert calls == ["unmute", "open", "unmute", "open"] and said == [mic_health.SAY["dead"]]
    hub.mic_problem(None)
    assert len(calls) == 4
