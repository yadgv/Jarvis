"""The Lock-in app on the hub: the phrases (lockin_words.py) and the hub's small copy (hub/lockin.py)."""
import ast
import importlib.util
import json
import os
import sys
from datetime import datetime

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import lockin_words as words  # noqa: E402

GOALS = [{"id": "g1", "name": "20 min workout", "tiny": "10 push-ups"},
         {"id": "g2", "name": "Quran, 2 pages", "tiny": "1 page"}]
TIMES = {"fajr": "06:23", "dhuhr": "12:19", "asr": "14:29", "maghrib": "16:46", "isha": "18:13"}


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ms(day, hhmm):
    return int(datetime.strptime(day + " " + hhmm, "%Y-%m-%d %H:%M").timestamp() * 1000)


def copy(**changes):
    return dict({"day": "2027-01-03", "at": ms("2027-01-03", "15:10"), "paused": False, "logged": ["fajr", "dhuhr"],
                 "goals": [dict(GOALS[0], area="body", done=True), dict(GOALS[1], area="deen", done=False)],
                 "sleep": 390, "got": [],
                 "times": {d: {p: ms(d, t) for p, t in TIMES.items()} for d in ("2027-01-03", "2027-01-04")}}, **changes)


class Clock:
    def __init__(self):
        self.to("2027-01-03", "15:12")

    def to(self, day, hhmm):
        self.t = ms(day, hhmm) / 1000

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def hub(tmp_path, clock):
    h = _load("lockin").LockIn(str(tmp_path), now=clock)
    assert h.sync(copy()) == {"ok": True, "waiting": []}
    return h


def test_python_38():
    for rel in ("lockin_words.py", "hub/lockin.py"):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            ast.parse(f.read(), feature_version=(3, 8))


@pytest.mark.parametrize("said, want", [
    ("Hikari, what's left today?", {"ask": "left"}),
    ("What do I have left to do today", {"ask": "left"}),
    ("How’s my day going?", {"ask": "left"}),
    ("I prayed Asr.", {"prayers": ["asr"]}),
    ("I just prayed Dhuhr and Asr at the mosque", {"prayers": ["dhuhr", "asr"]}),
    ("I just prayed", {"prayers": []}),
    ("I missed Fajr", {"in_app": True}),
    ("I prayed Isha yesterday", {"in_app": True}),
    ("I did my workout", {"goal": "g1", "how": "full"}),
    ("I did ten pushups", {"goal": "g1", "how": "tiny"}),
    ("I did the tiny version of Quran", {"goal": "g2", "how": "tiny"}),
    ("I read Quran today", {"goal": "g2", "how": "full"}),
    ("I slept from 11 to 6", {"sleep": ["23:00", "06:00"]}),
    ("I slept from 12:30 to 7:15 am last night", {"sleep": ["00:30", "07:15"]}),
    ("I slept 7 hours", {"sleep": None}),
    ("when is Asr", None), ("I did my homework", None), ("what's left in the fridge", None),
    ("I prayed for good weather", None), ("I read an article about workout plans for beginners", None),
    ("I slept badly", None), ("", None)])
def test_phrases(said, want):
    assert words.read(said, GOALS) == want


def test_two_goals_fit():
    more = GOALS + [{"id": "g3", "name": "Evening workout", "tiny": "Stretch"}]
    assert words.read("I did my workout", more) == {"goals": ["g1", "g3"]}


def test_whats_left(hub, clock):
    assert hub.answer("what's left today") == \
        "As of 3:10 PM, you have Asr and Quran, 2 pages left. Next is Maghrib at 4:46 PM."
    hub.sync(copy(logged=["fajr", "dhuhr", "asr"], goals=[dict(GOALS[0], area="body", done=True)]))
    assert hub.answer("what's left today") == "As of 3:10 PM, nothing is left right now. Next is Maghrib at 4:46 PM."
    hub.sync(copy(paused=True))
    assert hub.answer("what's left today") == "Today is paused, sir."


def test_yesterdays_copy_is_not_today(hub, clock):
    clock.to("2027-01-04", "02:00")  # before Fajr it is still the same day
    assert hub.answer("what's left today").startswith("As of 3:10 PM, you have Asr, Maghrib, Isha and")
    clock.to("2027-01-04", "09:00")
    assert hub.answer("what's left today") == \
        "I haven't heard from the app today. By the times, Fajr has come in. Open the app to update me."
    clock.to("2027-01-09", "09:00")
    assert hub.answer("what's left today") == "I don't have your day yet, sir. Open the Lock-in app."


def test_not_connected_means_not_for_me(tmp_path):
    h = _load("lockin").LockIn(str(tmp_path))
    assert h.answer("what's left today") is None and h.answer("I prayed Asr") is None


def test_logging_by_voice_comes_later(hub):
    for said in ("I prayed Asr", "I did my workout", "I slept from 11 to 6"):
        assert hub.answer(said) == "I can't log by voice yet, sir. Tap it in the app."
    assert hub.answer("I missed Fajr") == "Mark that one in the app, sir."
    assert hub.answer("when is Asr") is None


def test_bad_copies_change_nothing_and_extras_are_not_kept(hub, tmp_path):
    before = (tmp_path / "lockin.json").read_text()
    for bad in ({}, copy(day="today"), copy(at="now"), copy(logged="asr"), copy(goals=[1]), copy(times={"x": {}}),
                copy(times={"2027-01-03": {"fajr": "soon"}})):
        assert "error" in hub.sync(bad)
    assert (tmp_path / "lockin.json").read_text() == before
    hub.sync(copy(notes="private", place={"lat": 1}))
    assert "private" not in (tmp_path / "lockin.json").read_text() and "place" not in json.dumps(hub.for_pc({}))


def test_the_pc_gets_goals_times_and_answers(hub, tmp_path):
    got = hub.for_pc({})
    assert got["goals"] == GOALS and set(got["times"]) == {"2027-01-03", "2027-01-04"}
    assert hub.for_pc({"text": "what's left today"})["reply"].startswith("As of 3:10 PM")
    assert hub.for_pc({"text": "play music"}) == {"reply": None}
    assert _load("lockin").LockIn(str(tmp_path)).for_pc({}) == got  # after a restart
