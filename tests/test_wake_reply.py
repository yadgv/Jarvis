"""Calling Jarvis gets a spoken "Yes, sir?" (cached) instead of the beep."""
import numpy as np

import config
from audio import recorder, wake_reply


def _ready(monkeypatch, tmp_path, fish):
    # A background prepare() started elsewhere (main.py's start()) would use the
    # fakes below and remake the clips under us: start no more, and let any
    # running one finish before anything is patched.
    import threading
    monkeypatch.setattr(wake_reply, "start", lambda: None)
    for t in threading.enumerate():
        if t.name == "wake-replies":
            t.join(20)
    monkeypatch.setattr(wake_reply, "CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(wake_reply, "_voice_key", lambda: "v|1")
    monkeypatch.setattr(wake_reply, "_fish", fish)
    monkeypatch.setattr(wake_reply, "_game_on", lambda: False)
    monkeypatch.setattr(config, "WAKE_REPLIES", ("Sir?", "Yes, sir?"), raising=False)
    monkeypatch.setattr(config, "WAKE_REPLIES_AR", ("نعم؟",), raising=False)
    from brain import language
    monkeypatch.setattr(language, "_current", "en")
    wake_reply._clips.clear()
    wake_reply.prepare()


def test_replies_are_cached_and_said_instead_of_beep(monkeypatch, tmp_path):
    calls = []
    _ready(monkeypatch, tmp_path, lambda p: calls.append(p) or (np.ones(4410, np.int16), 44100))
    assert sorted(calls) == ["Sir?", "Yes, sir?", "نعم؟"]
    played = []
    monkeypatch.setattr(wake_reply.sd, "play", lambda a, r: played.append(a.size))
    assert recorder.chime(None) > 0.1 and played == [4410]
    # Next start: loaded from disk, no Fish call
    calls.clear()
    wake_reply._clips.clear()
    wake_reply.prepare()
    assert calls == [] and len(wake_reply._clips) == 3
    # Doesn't repeat the same one twice in a row
    a, b = wake_reply._last, (wake_reply.pick() and wake_reply._last)
    assert a != b


def test_game_mode_beeps_instead(monkeypatch, tmp_path):
    _ready(monkeypatch, tmp_path, lambda p: (np.ones(10, np.int16), 44100))
    monkeypatch.setattr(wake_reply, "_game_on", lambda: True)
    assert wake_reply.play() == 0.0


def test_nour_answers_in_arabic(monkeypatch, tmp_path):
    _ready(monkeypatch, tmp_path, lambda p: (np.ones(10, np.int16), 44100))
    from brain import language
    monkeypatch.setattr(language, "_current", "ar")
    wake_reply.pick()
    assert wake_reply._last == "نعم؟"
