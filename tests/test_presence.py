"""Desk presence sensor (hub/presence.py): LD2410C frames, away timing, lights, screen, desk time, reminders."""
import ast
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import presence  # noqa: E402

T0 = datetime(2026, 12, 5, 14, 0).timestamp()  # 2 PM: not quiet hours


def frame(state, move=0, still=0, dist=0, kind=2):
    data = bytes([kind, 0xAA, state, move & 255, move >> 8, 50, still & 255, still >> 8, 40, dist & 255, dist >> 8,
                  0x55, 0x00])
    return presence.HEADER + bytes([len(data), 0]) + data + presence.FOOTER


def test_python_38():
    with open(os.path.join(ROOT, "hub", "presence.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_parse_frames_split_and_junk():
    raw = b"\x00\x12" + frame(1, move=120) + frame(2, still=300)
    got, rest = presence.parse(raw[:20])
    assert got == []
    more, rest = presence.parse(rest + raw[20:])
    assert [r["state"] for r in more] == [1, 2]
    assert more[0]["move_cm"] == 120 and more[1]["still_cm"] == 300
    assert presence.parse(b"\xf4\xf3\xf2\xf1\xff\xff garbage" + frame(0))[0][0]["state"] == 0


def test_someone_respects_max_distance():
    assert not presence.someone({"state": 0})
    assert presence.someone({"state": 2, "still_cm": 400})
    assert not presence.someone({"state": 2, "still_cm": 400}, max_cm=200)
    assert presence.someone({"state": 3, "move_cm": 400, "still_cm": 90}, max_cm=200)


def test_presence_unknown_without_sensor_and_when_stale():
    p = presence.Presence()
    assert p.present(T0) is None and p.away_for(T0) is None
    p.feed(True, T0)
    assert p.present(T0 + 5) is True
    assert p.present(T0 + 60) is None  # no readings: sensor gone, act as if there's no sensor


def test_presence_leaves_after_debounce():
    p = presence.Presence()
    for t in range(0, 200, 2):
        p.feed(t < 10, T0 + t)
    assert p.present(T0 + 80) is True
    assert p.present(T0 + 198) is False
    assert 185 <= p.away_for(T0 + 198) <= 190


class Rec:
    def __init__(self):
        self.calls = []

    def __call__(self, *a):
        self.calls.append(a)
        return "ok"


def run(desk, there, start, end, step=5):
    """there: True = at the desk (30 cm), "room" = in the room (2 m), False = nobody."""
    cm = 30 if there is True else 200
    reading = {"state": 2 if there else 0, "move_cm": 0, "still_cm": cm if there else 0}
    for t in range(start, end, step):
        desk.feed([reading], T0 + t)
        desk.tick(T0 + t)


def make(tmp_path):
    light, speak, ping, screen = Rec(), Rec(), Rec(), Rec()
    d = presence.Desk(str(tmp_path), light=light, speak=speak, ping=ping, screen=screen, log=lambda *a: None)
    return d, light, speak, ping, screen


def test_light_off_when_away_and_back_on(tmp_path):
    d, light, speak, ping, screen = make(tmp_path)
    run(d, True, 0, 600)
    run(d, False, 600, 600 + 90 + 600 + 30)
    assert light.calls == [("off",)]
    assert ("dim",) in screen.calls and screen.calls[-1] == ("off",)
    run(d, True, 1400, 1420)
    assert light.calls[-1] == ("on",) and screen.calls[-1] == ("on",)


def test_manual_light_and_routines_are_respected(tmp_path):
    d, light, *_ = make(tmp_path)
    run(d, True, 0, 60)
    d.manual_light(routine="movie", now=T0 + 60)
    run(d, False, 60, 2000)
    assert light.calls == []  # movie night: hands off
    d2, light2, *_ = make(tmp_path)
    run(d2, True, 0, 60)
    run(d2, False, 60, 1000)
    d2.manual_light(now=T0 + 1000)  # he turned it on himself from the phone while away
    run(d2, True, 1000, 1020)
    assert light2.calls == [("off",)]  # not turned on again by us


def test_no_light_on_in_quiet_hours(tmp_path):
    d, light, *_ = make(tmp_path)
    night = datetime(2026, 12, 5, 1, 0).timestamp() - T0
    run(d, True, int(night), int(night) + 60)
    run(d, False, int(night) + 60, int(night) + 900)
    run(d, True, int(night) + 900, int(night) + 910)
    assert light.calls == [("off",)]


def test_desk_time_logged(tmp_path):
    d, *_ = make(tmp_path)
    run(d, True, 0, 1800)
    run(d, False, 1800, 2000)
    lines = [json.loads(x) for x in open(os.path.join(str(tmp_path), "desk.jsonl"))]
    assert len(lines) == 1 and 29 * 60 <= lines[0]["end"] - lines[0]["start"] <= 31 * 60
    s = d.summary(days=7, now=T0 + 2000)
    assert s["today_min"] == 30 and len(s["days"]) == 7 and s["now_min"] is None


def test_desk_summary_splits_midnight():
    mid = datetime(2026, 12, 5).timestamp()
    s = presence.desk_summary([{"start": mid - 1800, "end": mid + 600}], now=mid + 3600, days=2)
    assert s["days"] == [["2026-12-04", 30], ["2026-12-05", 10]]


def test_reminders_held_while_away(tmp_path):
    d, light, speak, ping, screen = make(tmp_path)
    d.remind("Sir, a reminder: call mom.", now=T0)  # no sensor: said at once
    assert speak.calls == [("Sir, a reminder: call mom.",)]
    run(d, True, 0, 30)
    run(d, False, 30, 300)
    d.remind("Sir, a reminder: water.", now=T0 + 300)
    assert len(speak.calls) == 1 and ping.calls
    run(d, True, 300, 310)
    assert "water" in speak.calls[-1][0]


def test_sensor_failure_changes_nothing(tmp_path):
    d, light, speak, ping, screen = make(tmp_path)
    for t in range(0, 3000, 5):
        d.tick(T0 + t)  # never any reading
    assert light.calls == [] and screen.calls == [] and not d.room_empty(T0 + 3000)
    assert d.summary(now=T0) is None
    run(d, False, 3000, 3700)  # empty room, then the sensor dies
    assert d.room_empty(T0 + 3695)
    d.tick(T0 + 3800)
    assert not d.room_empty(T0 + 3800) and screen.calls[-1] == ("on",)


def test_wake_gate_skips_only_quiet_empty_room():
    empty = [False]
    gate = presence.WakeGate(lambda now: empty[0])
    seen = []

    def predict(c):
        seen.append(c)
        return {"hey_jarvis": 0.0}
    assert gate.scores(predict, 1, False, now=0) == {"hey_jarvis": 0.0}
    empty[0] = True
    for i in range(2, 12):
        assert gate.scores(predict, i, False, now=10 + i) == {}
    gate.scores(predict, 99, True, now=30)  # a loud sound: the model hears the last skipped audio first
    assert seen[0] == 1 and seen[-1] == 99 and len(seen) == 1 + 8 + 1
    assert gate.scores(predict, 100, False, now=31) is not None and seen[-1] == 100  # still hot for 2 s
    gate2 = presence.WakeGate(lambda now: 1 / 0)  # a broken check never stops listening
    assert gate2.scores(predict, 5, False, now=0)


def test_reminder_text():
    pytest = __import__("pytest")
    pytest.importorskip("numpy")
    pytest.importorskip("requests")
    import nano_hub
    assert nano_hub.reminder_text("remind me in 10 minutes to call mom") == "call mom"
    assert nano_hub.reminder_text("remind me in 5 minutes") == ""


def test_live_card_distance_and_how_long(tmp_path):
    d, *_ = make(tmp_path)
    assert d.live(T0) is None  # no sensor: the phone hides the card
    for t in range(0, 600, 5):
        d.feed([{"state": 2, "still_cm": 35, "still_energy": 60, "dist_cm": 90}], T0 + t)
        d.tick(T0 + t)
    got = d.live(T0 + 600)
    assert got["present"] and got["zone"] == "desk" and got["dist_cm"] == 35 and not got["moving"] and 590 <= got["for_s"] <= 600
    run(d, False, 600, 900)
    got = d.live(T0 + 900)
    assert not got["present"] and got["zone"] == "away" and got["dist_cm"] is None and got["for_s"] > 150 and got["today_min"] == 10


def test_desk_questions(tmp_path):
    d, *_ = make(tmp_path)
    assert d.answer("what's the weather", T0) is None
    assert "can't see the desk sensor" in d.answer("how long have I been sitting at my desk", T0)
    run(d, True, 0, 1800)
    for q in ("how long have i been sitting at my desk", "how long have i been at my desk for",
              "how long have I been sitting here"):
        assert "30 minutes" in d.answer(q, T0 + 1800), q
    assert "sat down at 2:00 PM" in d.answer("when did i sit down", T0 + 1800)
    assert "30 minutes at the desk today" in d.answer("how much desk time today", T0 + 1800)
    run(d, False, 1800, 2400)
    assert "left the desk at 2:29 PM" in d.answer("when did i leave", T0 + 2400)
    assert "empty" in d.answer("is anyone at my desk", T0 + 2400)


def test_two_zones(tmp_path):
    d, light, speak, ping, screen = make(tmp_path)
    news = ["You have 2 new emails."]
    d.debrief = lambda: news[0]
    run(d, "room", 0, 300)  # in the room, not at the desk: no desk time, screen dims
    assert d.zone(T0 + 300) == "room" and screen.calls[-1] == ("dim",)
    assert speak.calls == []  # first sighting after start: no welcome
    run(d, False, 300, 1300)  # out of the room 15 min: light off
    assert light.calls == [("off",)]
    run(d, "room", 1300, 1900)  # walks in: light on + short welcome, no debrief yet
    assert light.calls[-1] == ("on",) and speak.calls == [("Welcome back, sir.",)]
    run(d, True, 1900, 1920)  # sits down after 30+ min away from the desk: debrief
    assert d.zone(T0 + 1920) == "desk" and speak.calls[-1] == ("You have 2 new emails.",)
    assert screen.calls[-1] == ("on",)


def test_zone_edge_margin():
    z = presence.Zone(40, 20)
    z.feed_readings([{"state": 2, "still_cm": 50}], T0)
    assert not z.present(T0)  # 50 cm: not in yet
    z.feed_readings([{"state": 2, "still_cm": 38}], T0 + 1)
    z.feed_readings([{"state": 2, "still_cm": 55}], T0 + 2)
    assert z.last_seen == T0 + 2  # leaning back to 55 cm still counts
    z.feed_readings([{"state": 2, "still_cm": 70}], T0 + 3)
    assert z.last_seen == T0 + 2


def test_room_question(tmp_path):
    d, *_ = make(tmp_path)
    run(d, "room", 0, 30)
    assert "Yes, sir" in d.answer("is anyone in my room", T0 + 30)


def test_status_says_away_from_room(tmp_path):
    d, *_ = make(tmp_path)
    run(d, False, 0, 400)
    assert d.status(T0 + 400).startswith("away from room") and d.zone(T0 + 400) == "away"


def test_sun_times_courtice():
    from datetime import date
    rise, sset = presence.sun_times(date(2026, 12, 5), 43.91, -78.74)
    # Courtice, Dec 5: sunrise ~7:32, sunset ~16:38 EST (UTC-5) = 12:32 / 21:38 UTC
    assert abs(rise - datetime(2026, 12, 5, 12, 32, tzinfo=timezone.utc).timestamp()) < 300
    assert abs(sset - datetime(2026, 12, 5, 21, 38, tzinfo=timezone.utc).timestamp()) < 300
    assert not presence.sun_down((rise + sset) / 2, 43.91, -78.74)


def test_light_on_only_after_sunset(tmp_path, monkeypatch):
    d, light, *_ = make(tmp_path)
    d.home = (43.91, -78.74)
    monkeypatch.setattr(presence, "sun_down", lambda now, lat, lon: False)  # daytime
    run(d, "room", 0, 30)
    run(d, False, 30, 1000)
    run(d, "room", 1000, 1010)
    assert light.calls == [("off",)]  # off any time, but not back on in daylight
    monkeypatch.setattr(presence, "sun_down", lambda now, lat, lon: True)
    run(d, False, 1010, 2000)
    run(d, "room", 2000, 2010)
    assert light.calls[-1] == ("on",)


def test_quiet_hours_are_midnight_to_7(tmp_path):
    d, *_ = make(tmp_path)
    at = lambda h: datetime(2026, 12, 5, h, 30).timestamp()  # noqa: E731
    assert not d._quiet_hours(at(23)) and d._quiet_hours(at(0)) and d._quiet_hours(at(6)) and not d._quiet_hours(at(7))


def _at(h, m=0, day=5):
    return int(datetime(2026, 12, day, h, m).timestamp() - T0)


def test_good_morning_instead_of_debrief_after_sleeping(tmp_path):
    """ziad, Dec 7: waking up isn't 'welcome back'. Desk at night, in bed (room) all night, desk at 8 AM."""
    d, light, speak, ping, screen = make(tmp_path)
    d.debrief = lambda: "You have 2 new emails."
    d.morning = lambda: "Good morning, sir. Sunny today."
    run(d, True, _at(23), _at(23, 30))
    run(d, "room", _at(23, 30), _at(8, day=6), step=10)
    run(d, True, _at(8, day=6), _at(8, 1, day=6))
    assert speak.calls == [("Good morning, sir. Sunny today.",)]
    run(d, False, _at(8, 1, day=6), _at(9, day=6))  # out for an hour, back at the desk: the usual debrief
    run(d, True, _at(9, day=6), _at(9, 1, day=6))
    assert speak.calls[1:] == [("Welcome back, sir.",), ("You have 2 new emails.",)]


def test_good_night_then_first_return_to_room_is_good_morning(tmp_path):
    d, light, speak, ping, screen = make(tmp_path)
    d.debrief = lambda: "news"
    d.morning = lambda: "Good morning, sir."
    run(d, "room", _at(22), _at(22, 5))
    d.went_to_sleep(now=T0 + _at(22, 5))
    run(d, False, _at(22, 5), _at(9, day=6), step=30)  # slept out of the sensor's range
    run(d, "room", _at(9, day=6), _at(9, 5, day=6))
    run(d, True, _at(9, 5, day=6), _at(9, 6, day=6))  # then sits down: no welcome, no debrief on top
    assert speak.calls == [("Good morning, sir.",)]


def test_no_good_morning_without_a_night_or_twice(tmp_path):
    d, light, speak, ping, screen = make(tmp_path)
    d.debrief = lambda: "news"
    d.morning = lambda: "Good morning, sir."
    run(d, True, _at(8, day=6), _at(8, 5, day=6))  # left the desk after 4 AM
    run(d, False, _at(8, 5, day=6), _at(9, day=6), step=10)
    run(d, True, _at(9, day=6), _at(9, 1, day=6))
    assert speak.calls == [("Welcome back, sir.",), ("news",)]
    d.said_good_morning(now=T0 + _at(9, 2, day=6))
    assert not d.morning_due(T0 + _at(10, day=6))


def test_desk_summary_more_numbers():
    """Dec 8 (ziad): today's timeline, stretches, breaks, hour pattern, previous period."""
    mid = datetime(2026, 12, 5).timestamp()
    h = 3600
    sessions = [{"start": mid - 86400 + 10 * h, "end": mid - 86400 + 11 * h},          # yesterday 1 h
                {"start": mid + 9 * h, "end": mid + 10.5 * h},                          # today 90 min
                {"start": mid + 11 * h, "end": mid + 11.5 * h}]                         # break 30, then 30
    s = presence.desk_summary(sessions, now=mid + 12 * h, days=1)
    t = s["today"]
    assert t["timeline"] == [[540, 630], [660, 690]] and t["first"] == "09:00" and t["last"] == "11:30"
    assert t["stretches"] == 2 and t["breaks"] == 1 and t["longest_break_min"] == 30 and t["longest_min"] == 90
    assert s["prev_total_min"] == 60 and s["total_min"] == 120 and s["long_sits"] == 1
    assert s["hours"][9] == 60 and s["hours"][10] == 30 and s["best_day"] == ["2026-12-05", 120]
