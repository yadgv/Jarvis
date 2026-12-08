"""Learned habits, follow-ups and health nudges (hub/routines.py, proactive.Health)."""
import ast
import os
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import proactive  # noqa: E402
import routines  # noqa: E402


def test_python_38():
    with open(os.path.join(ROOT, "hub", "routines.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def at(day, h, m=0):
    return datetime(2026, 12, day, h, m)


class Out:
    def __init__(self, tmp, t):
        self.said = []
        self.n = proactive.Nudger(str(tmp), self.said.append, self.said.append, proactive.WhyLog(str(tmp)),
                                  clock=lambda: t[0])


def test_command_key():
    assert routines.command_key("turn on the lights") == "lights on"
    assert routines.command_key("lights off") == "lights off"
    assert routines.command_key("what's the weather") is None


def test_learns_asks_and_automates(tmp_path):
    r = routines.RoutineLearner(str(tmp_path))
    for day in (2, 3, 4, 5):
        r.saw("routine:focus", now=at(day, 16, day).timestamp())
    r.saw("lights on", now=at(6, 9).timestamp())
    assert r.habits(now=at(8, 12).timestamp()) == {"routine:focus": 16 * 60 + 4}
    t = [at(8, 15, 50).timestamp()]
    o, ran = Out(tmp_path, t), []
    r.tick(at(8, 15, 50), o.n, ran.append)
    assert o.said == ["Sir, you usually start focus mode around 4:04 PM. Want me to do that for you automatically "
                      "from now on?"]
    assert "I'll start focus mode around 4:04 PM" in r.answer("yes please", now=t[0] + 60)
    t[0] = at(9, 16, 5).timestamp()
    r.tick(at(9, 16, 5), o.n, lambda text: ran.append(text) or "Focus mode, sir.")
    r.tick(at(9, 16, 6), o.n, ran.append)
    assert ran == ["focus mode"]
    assert "Focus mode, sir." in o.said
    assert "focus mode at 4:04 PM" in r.answer("what do you do automatically")
    assert "stop doing focus mode" in r.answer("stop doing focus mode automatically")
    r2 = routines.RoutineLearner(str(tmp_path))
    assert r2.state["routine:focus"]["status"] == "no"


def test_said_no_never_asks_again(tmp_path):
    r = routines.RoutineLearner(str(tmp_path))
    for day in (2, 3, 4, 5):
        r.saw("lights off", now=at(day, 23, 30).timestamp())
    t = [at(8, 23, 10).timestamp()]
    o = Out(tmp_path, t)
    r.tick(at(8, 23, 10), o.n, print)
    assert not o.said  # quiet hours (23-8): not asked at night
    t[0] = at(8, 14).timestamp()
    r.pending = ("lights off", 1410, t[0])
    assert r.answer("no", now=t[0]) == "Okay, I won't ask about that again."


def test_followups(tmp_path):
    f = routines.FollowUps(str(tmp_path), clock=lambda: at(7, 14).timestamp())
    assert f.heard("I need to email my professor about the lab") == "email my professor about the lab"
    assert f.heard("I need to know the weather") is None
    assert f.heard("Do I need to bring a jacket?") is None
    assert f.heard("I have to go to bed") is None
    assert f.heard("set a timer, I need to leave in 10 minutes") is None
    t = [at(8, 18, 1).timestamp()]
    o = Out(tmp_path, t)
    f.tick(at(8, 17, 59), o.n)
    f.tick(at(8, 18, 1), o.n)
    assert o.said == ["Sir, yesterday you said you needed to email my professor about the lab. Did you get to it?"]
    assert f.answer("not yet", now=t[0]) == "No worries. I'll check again tomorrow."
    assert "email my professor" in f.answer("what's on my list", now=t[0])
    assert f.answer("i finished the professor email", now=t[0]).startswith("Nice, crossed off")
    assert f.answer("what's on my list", now=t[0]) == "Your list is empty, sir."


class Desk:
    def __init__(self):
        self.where, self.session = "desk", None

    def zone(self, now=None):
        return self.where


def test_health(tmp_path):
    d = Desk()
    h = proactive.Health(d)
    t = [at(8, 14).timestamp()]
    o = Out(tmp_path, t)
    d.session = at(8, 13, 5).timestamp()
    h.tick(at(8, 14), o.n)
    assert o.said == ["You've been sitting for 55 minutes, sir. Stand up and stretch for a minute."]
    h.tick(at(8, 14, 1), o.n)
    assert len(o.said) == 1
    t[0] = at(8, 16, 1).timestamp()
    h.tick(at(8, 16, 1), o.n)
    assert "have some water" in o.said[-1]
    d.where = None
    t[0] = at(8, 19).timestamp()
    h.tick(at(8, 19), o.n)  # no sensor: nothing
    assert "have some water" in o.said[-1] and len(o.said) == 3
    d.where, d.session = "desk", at(9, 0, 55).timestamp()
    t[0] = at(9, 1, 10).timestamp()
    h.tick(at(9, 1, 10), o.n)
    assert o.said[-1].startswith("It's past 1, sir.")
