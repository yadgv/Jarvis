"""Dec 30: a "Hey Jarvis" wake set off by a game or a call stays silent; a real call still gets through."""
import importlib.util
import os
import time

import numpy as np
import pytest

import test_room_hub as r

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIP = np.full(8000, 3000, np.int16)


@pytest.fixture
def nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("text", ["Hey Jarvis.", "Hey Travis.", "Hey, Doris.", "Jervis", "bro wait hey jarvis",
                                  "Hey Hikari", "Nour", "\u062c\u0627\u0631\u0641\u064a\u0633"])
def test_real_calls_pass(nano, text):
    assert nano.sounds_like_call(text)


@pytest.mark.parametrize("text", ["", "Thank you.", "split it both ways.", "Hold well, let's go.", "So good.",
                                  "Do a clutch on the game right now. Show him everything.", "Ah, what?",
                                  "I'll make you come under there enough.", "\u00c9 isso a\u00ed."])
def test_room_talk_does_not(nano, text):
    assert not nano.sounds_like_call(text)


@pytest.mark.parametrize("answer,ok", [(None, True), ("", False), ("Hey Travis.", True), ("So good.", False)])
def test_heard_call(nano, monkeypatch, answer, ok):
    monkeypatch.setattr(nano, "_groq_stt", lambda s, k, spot: (answer, False))
    assert nano.heard_call(CLIP, {"GROQ_API_KEY": "k"}) is ok


def test_slow_check_counts_as_called(nano, monkeypatch):
    monkeypatch.setattr(nano, "_groq_stt", lambda s, k, spot: (time.sleep(0.5), False))
    assert nano.heard_call(CLIP, {"GROQ_API_KEY": "k"}, wait=0.05)


def _woken(nano, monkeypatch, heard, judge, sure):
    monkeypatch.setattr(nano, "_wake_judge", lambda text, keys: judge)
    hub, said = r._talking_hub(nano, monkeypatch, heard, ["Done, sir."])
    greeted = []
    hub.voice.reply = lambda: greeted.append(1)
    hub.name_wake = True
    hub.converse(sure=sure)
    return greeted, said


def test_doubtful_wake_is_silent(nano, monkeypatch):
    assert _woken(nano, monkeypatch, ["\u00c9 isso a\u00ed."], False, False) == ([], [])
    assert _woken(nano, monkeypatch, ["split it both ways"], None, False) == ([], [])  # the check is down


def test_doubtful_wake_still_does_what_he_asks(nano, monkeypatch):
    assert _woken(nano, monkeypatch, ["Lights on."], False, False) == ([], ["Done, sir."])


def test_sure_wake_greets(nano, monkeypatch):
    assert _woken(nano, monkeypatch, ["lights on"], None, True) == ([1], ["Done, sir."])
