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


class _Stream:
    def __init__(self, fail_start=0):
        self.fail_start, self.started = fail_start, 0

    def stop(self):
        pass

    def start(self):
        if self.fail_start:
            self.fail_start -= 1
            raise OSError("no mic yet")
        self.started += 1


def test_pc_reopens_the_mic_after_a_driver_error(monkeypatch):
    """Dec 9: a PortAudioError ('There is no driver installed') used to end the voice loop for good."""
    import main
    from audio import recorder

    class PortAudioError(Exception):
        pass
    assert main.audio_error(PortAudioError("x")) and not main.audio_error(ValueError("x"))
    opened, naps = [], []

    def open_stream():
        s = _Stream(fail_start=1 if not opened else 0)
        opened.append(s)
        return s
    monkeypatch.setattr(main, "open_stream", open_stream)
    monkeypatch.setattr(recorder, "check_mic", lambda: True)
    monkeypatch.setattr(main, "say", lambda *a, **k: None)
    new = main._reopen(wait=0, sleep=naps.append)
    assert new is opened[1] and new.started == 1 and naps == [0]
    monkeypatch.setattr(main, "_reopen", lambda: "fresh")
    assert main.mic_problem("dead", _Stream(), reopen=True) == "fresh"
    old = _Stream()
    assert main.mic_problem("dead", old) is old and old.started == 1  # same device: just restarted


def test_tests_cannot_open_things():
    from conftest import _may_run
    assert _may_run(["git", "status"]) and _may_run([__import__("sys").executable, "-c", "pass"])
    for bad in (["notepad.exe"], "git status && start https://x.com", ["bash", "-c", "explorer.exe ."],
                ["cmd", "/c", "notes.html"], ["cmd", "/c", "start", "x"]):
        assert not _may_run(bad), bad
    assert _may_run("git log", shell=True)
