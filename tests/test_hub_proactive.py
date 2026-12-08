"""Hikari speaking up first (hub/proactive.py): nudges, why log, evening preview, leave-now, study."""
import ast
import os
import sys
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import proactive  # noqa: E402


def test_python_38():
    with open(os.path.join(ROOT, "hub", "proactive.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


class Box:
    def __init__(self):
        self.said, self.pinged, self.away = [], [], False

    def nudger(self, folder, t):
        why = proactive.WhyLog(str(folder))
        return proactive.Nudger(str(folder), self.said.append, self.pinged.append, why,
                                out=lambda: self.away, clock=lambda: t[0])


def ts(h, m=0, day=8):
    return datetime(2026, 12, day, h, m).timestamp()


def test_nudge_once_quiet_hours_and_out(tmp_path):
    b, t = Box(), [ts(14)]
    n = b.nudger(tmp_path, t)
    assert n.send("k", "hello", "test")
    assert not n.send("k", "hello", "test")  # once a day
    t[0] = ts(23, 30)
    assert not n.send("k2", "late", "test")  # quiet hours
    assert n.send("k3", "leave now", "test", urgent=True)
    t[0] = ts(15)
    b.away = True
    assert not n.send("water", "drink", "test", here_only=True)
    assert n.send("k4", "to phone", "test")
    assert b.pinged == ["to phone"] and b.said == ["hello", "leave now"]


def test_rate_limit_goes_to_telegram(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_NUDGES_PER_HOUR", "2")
    b, t = Box(), [ts(14)]
    n = b.nudger(tmp_path, t)
    for i in range(3):
        n.send("k{}".format(i), "n{}".format(i), "test")
    assert b.said == ["n0", "n1"] and b.pinged == ["n2"]


def test_mute_and_unmute(tmp_path):
    b, t = Box(), [ts(14)]
    n = b.nudger(tmp_path, t)
    assert "No nudges until 3 PM" in n.mute("be quiet for an hour")
    assert not n.send("k", "x", "test")
    assert n.mute("you can nudge me again")
    assert n.send("k", "x", "test")
    assert n.mute("stop nudging me") and n.muted(ts(20))
    assert n.mute("what's the weather") is None


def test_why_answers(tmp_path):
    why = proactive.WhyLog(str(tmp_path))
    why.add("turned your light off", "you'd been out of the room 10 minutes", now=ts(14))
    why.add("told you: drink water", "you'd been at the desk 2 hours", now=ts(14, 30))
    said = why.answer("why did the light turn off", now=ts(14, 31))
    assert said.startswith("Turned your light off 31 minutes ago, because you'd been out of the room")
    assert "drink water" in why.answer("why did you do that", now=ts(14, 31))
    assert why.answer("what time is it", now=ts(14, 31)) is None
    assert "2 PM" in why.digest(datetime(2026, 12, 8, 22))


def ev(title, start, mins=60, where="", canvas=False, all_day=False):
    return {"title": title, "start": start, "end": start + timedelta(minutes=mins), "where": where,
            "canvas": canvas, "all_day": all_day}


def planner(tmp_path, b, t, events, drive=20, code=0):
    n = b.nudger(tmp_path, t)
    w = {"code": code, "temp": -2, "tomorrow": {"hi": 1, "lo": -12, "rain": 10, "code": 71, "snow": 4}}
    return proactive.Planner(str(tmp_path), dict, lambda k, now, d: events, n, (43.9, -78.7),
                             weather=lambda home: w, travel=lambda place, home, cache: drive)


def test_leave_now_with_snow(tmp_path):
    b, t = Box(), [ts(13)]
    p = planner(tmp_path, b, t, [ev("Dentist", datetime(2026, 12, 8, 14), where="123 King St, Oshawa")], code=73)
    p.tick(datetime(2026, 12, 8, 13, 15))
    assert not b.said  # 45 min left, leave at 40 (20 drive + 10 + 10 snow)
    p.tick(datetime(2026, 12, 8, 13, 21))
    assert len(b.said) == 1 and "Time to leave for Dentist" in b.said[0] and "snowing" in b.said[0]
    p.tick(datetime(2026, 12, 8, 13, 25))
    assert len(b.said) == 1


def test_headsup_for_online_event(tmp_path):
    b, t = Box(), [ts(13)]
    p = planner(tmp_path, b, t, [ev("Team call", datetime(2026, 12, 8, 14), where="https://zoom.us/j/1")])
    p.tick(datetime(2026, 12, 8, 13, 45))
    assert not b.said
    p.tick(datetime(2026, 12, 8, 13, 51))
    assert b.said == ["Team call starts in 9 minutes, sir."]


def test_evening_preview(tmp_path):
    b, t = Box(), [ts(21, 5)]
    events = [ev("Calc lecture", datetime(2026, 12, 9, 9)), ev("Gym", datetime(2026, 12, 9, 17)),
              ev("Lab 4", datetime(2026, 12, 9, 23, 59), canvas=True)]
    p = planner(tmp_path, b, t, events)
    p.tick(datetime(2026, 12, 8, 20, 50))
    assert not b.said
    p.tick(datetime(2026, 12, 8, 21, 5))
    said = b.said[0]
    assert "starting with Calc lecture at 9 AM" in said and "in bed by 12 AM" in said
    assert "Due tomorrow: Lab 4" in said and "snow" in said and "Bundle up" in said


def test_study_nudge(tmp_path):
    b, t = Box(), [ts(16, 2)]
    p = planner(tmp_path, b, t, [ev("Essay 2", datetime(2026, 12, 9, 23, 59), canvas=True)])
    p.tick(datetime(2026, 12, 8, 16, 2))
    p.tick(datetime(2026, 12, 8, 16, 3))
    assert b.said == ["Heads up, Essay 2 is due tomorrow. Want to start on it now? Say focus mode and I'll set you up."]


def test_travel_lookup_uses_osm(monkeypatch):
    calls = []

    class R:
        def __init__(self, j):
            self.j = j

        def json(self):
            return self.j

    def get(url, **k):
        calls.append(url)
        if "nominatim" in url:
            return R([{"lat": "43.9", "lon": "-78.8"}])
        return R({"routes": [{"duration": 600}]})
    cache = {}
    assert proactive.travel_minutes("Oshawa Centre", (43.91, -78.74), cache, get=get) == 12
    assert proactive.travel_minutes("Oshawa Centre", (43.91, -78.74), cache, get=get) == 12
    assert len(calls) == 2
