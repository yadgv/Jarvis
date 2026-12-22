"""Dec 22: timers/alarms managed by voice and kept over a restart, weather and calendar with no model,
music volume, relative light brightness, wall scenes on the hub, the widget's day."""
import importlib
import json
import os
import sys
from datetime import datetime, timedelta

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUB = os.path.join(ROOT, "hub")
NOW = datetime(2026, 12, 22, 0, 30)  # a Tuesday


def _load(name):
    for p in (ROOT, HUB):
        if p not in sys.path:
            sys.path.insert(0, p)
    return importlib.import_module(name)


@pytest.fixture
def nano(monkeypatch):
    n = _load("nano_hub")
    monkeypatch.setattr(n, "_ring", lambda *a, **k: None)
    monkeypatch.setattr(n, "TIMERS_FILE", None)
    monkeypatch.setattr(n, "_rang", [None])
    del n._timers[:]
    yield n
    del n._timers[:]


def say(n, text, now=NOW):
    return n.fixed_command(text, speak=lambda t: None, now=now, keys={})


def test_cancel_one_timer_keeps_the_rest(nano):
    say(nano, "set a 20 minute timer")
    say(nano, "set a pasta timer for 9 minutes")
    say(nano, "wake me at 7:15")
    assert say(nano, "how long is left on the pasta timer") == "You have the pasta timer with 9 minutes left, sir."
    assert say(nano, "cancel my timer").startswith("Which one, sir?")
    assert say(nano, "cancel the pasta timer") == "Pasta timer cancelled, sir."
    assert say(nano, "cancel all timers") == "Timer cancelled, sir."
    assert say(nano, "what alarms do I have") == "You have an alarm at 7:15 AM, sir."
    assert say(nano, "cancel my alarm") == "Alarm cancelled, sir."
    assert say(nano, "what timers do I have") == "You have no timers running, sir."
    assert say(nano, "what alarm clock should I buy") is None


def test_add_time_moves_the_timer_instead_of_a_new_one(nano):
    say(nano, "set a 10 minute timer")
    assert say(nano, "add 5 minutes to my timer") == "Added 5 minutes, sir. It ends at 12:45 AM."
    assert len(nano._timers) == 1


@pytest.mark.parametrize("text, reply", [
    ("remind me to take out the trash at 8pm tomorrow", "I'll remind you tomorrow at 8:00 PM to take out the trash, sir."),
    ("remind me on friday at 5 to call mom", "I'll remind you Friday at 5:00 PM to call mom, sir."),
    ("remind me to call mom in 10 minutes", "I'll remind you at 12:40 AM to call mom, sir."),
    ("remind me to study for 2 hours tomorrow", "I'll remind you tomorrow at 9:00 AM to study for 2 hours, sir."),
    ("remind me when I get home to eat", None),
    ("set a 6 am alarm", "Alarm set for 6:00 AM, sir."),
    ("set an alarm for 7 am on weekdays", "Alarm set for 7:00 AM every weekday, sir."),
    ("remind me every friday at 1 to read", "I'll remind you at 1:00 PM every Friday to read, starting Friday, sir."),
])
def test_reminder_and_alarm_words(nano, text, reply):
    assert say(nano, text) == reply


def test_repeating_alarm_comes_back_and_cancelled_ones_stay_quiet(monkeypatch):
    n = _load("nano_hub")
    monkeypatch.setattr(n, "TIMERS_FILE", None)
    said, days = [], []
    past = datetime.now() - timedelta(seconds=1)
    del n._timers[:]
    try:
        n._timers.append((past, "a"))
        n._ring(past, said.append, "one", (past, "a"), lambda: days.append(1))
        n._ring(past, said.append, "cancelled", (past, "b"), lambda: days.append(2))
        assert said == ["one"] and days == [1] and n._rang[0][1] == "a"
    finally:
        del n._timers[:]
        n._rang[0] = None


def test_snooze_after_an_alarm(nano):
    nano._rang[0] = (NOW, "wake me at 7")
    assert say(nano, "snooze") == "Okay sir, 9 minutes more."
    assert nano._timers == [(NOW + timedelta(minutes=9), "alarm snoozed")]
    assert say(nano, "snooze") is None


def test_timers_survive_a_restart(nano, tmp_path, monkeypatch):
    path = str(tmp_path / "timers.json")
    assert nano.restore_timers(path, lambda t: None, now=NOW) == 0
    say(nano, "wake me at 7:15")
    say(nano, "turn the lights off at 11 pm")
    del nano._timers[:]  # the restart
    monkeypatch.setattr(nano, "TIMERS_FILE", None)
    assert nano.restore_timers(path, lambda t: None, now=NOW) == 2
    assert [x[1] for x in nano._timers] == ["wake me at 7:15", "lights off"]
    assert nano.cancel_timer("lights off") == 1
    assert [x[1] for x in json.load(open(path))] == ["wake me at 7:15"]


# ---------- weather ----------

def _forecast(wet_day=1, code=63):
    hours = [datetime(2026, 12, 22) + timedelta(hours=i) for i in range(8 * 24)]
    wet = [h.date() == (datetime(2026, 12, 22) + timedelta(days=wet_day)).date() and h.hour >= 14 for h in hours]
    return {"current": {"time": "2026-12-22T00:30", "temperature_2m": -4.2, "apparent_temperature": -9.6,
                        "weather_code": 3, "wind_speed_10m": 12},
            "hourly": {"time": [h.strftime("%Y-%m-%dT%H:%M") for h in hours],
                       "temperature_2m": [h.day - 20 + h.hour / 12.0 for h in hours],
                       "apparent_temperature": [h.day - 24 + h.hour / 12.0 for h in hours],
                       "precipitation_probability": [85 if w else 5 for w in wet],
                       "weather_code": [code if w else 2 for w in wet]},
            "daily": {"time": ["2026-12-22"], "weather_code": [2], "temperature_2m_max": [4], "temperature_2m_min": [2],
                      "precipitation_probability_max": [5]}}


@pytest.fixture
def weather(monkeypatch):
    w = _load("hub_weather")
    monkeypatch.setattr(w, "fetch", lambda lat, lon, get=None: _forecast())
    return w


HOME = (43.91, -78.74, "Courtice")


@pytest.mark.parametrize("text, want", [
    ("is it going to rain tomorrow", "Yes, rain is likely tomorrow from about 2 PM, 85%, sir. Take an umbrella."),
    ("will it snow on friday", "No, sir. Only a 5% chance Friday."),
    ("do I need a coat tomorrow morning", "Yes, a warm coat, sir. It'll feel like 0 degrees tomorrow morning."),
    ("will it snow this week", "No snow this week, sir, just rain Wednesday. 2 to 9 degrees."),
    ("how cold is it", "It's minus 4 and cloudy, sir, but feels like minus 10. High of 4 degrees."),
    ("what's the weather this weekend", "Saturday: partly cloudy, 6 to 8 degrees. Sunday: partly cloudy, 7 to 9 degrees, sir."),
])
def test_weather_answers(weather, text, want):
    assert weather.answer(text.lower(), HOME, NOW) == want


@pytest.mark.parametrize("text", ["remind me tomorrow at 5 to check the weather", "play here comes the rain again",
                                  "why is it cold in space", "turn the lights warm", "what's your cpu temperature",
                                  "what was the weather yesterday"])
def test_not_a_weather_question(weather, text):
    assert weather.answer(text, HOME, NOW) is None


def test_weather_somewhere_else(weather, monkeypatch):
    monkeypatch.setattr(weather, "place", lambda name, get=None: (43.7, -79.4, name.title()))
    assert "in Toronto" in weather.answer("what's the weather in toronto tomorrow", HOME, NOW)


# ---------- calendar ----------

def _ev(day, a, b, title):
    return {"start": datetime(2026, 12, day, a), "end": datetime(2026, 12, day, b), "title": title, "all_day": False}


EVENTS = [_ev(22, 9, 10, "Dentist"), _ev(24, 14, 16, "Date"), _ev(26, 18, 20, "Dinner")]


@pytest.mark.parametrize("text, want", [
    ("what's on my calendar today", "Today you have Dentist at 9 AM, sir."),
    ("what is on my calendar tomorrow", "Nothing on your calendar tomorrow, sir."),
    ("when is my next event", "Dentist today at 9 AM, sir."),
    ("am i free on wednesday afternoon", "Yes sir, you're free Wednesday afternoon."),
    ("am i free thursday afternoon", "Not entirely, sir. Thursday afternoon you have Date from 2 PM to 4 PM."),
    ("what do i have this weekend", "This weekend, sir: Saturday Dinner at 6 PM."),
    ("add gym to my calendar tomorrow", None),
    ("what do i have to do to pass math", None),
    ("what's on my calendar next week", None),
])
def test_calendar_answers(text, want):
    assert _load("hub_calendar").answer(text, EVENTS, NOW) == want


def test_kept_week_is_read_once(nano, monkeypatch):
    calls = []
    monkeypatch.setattr(nano, "week_events", lambda keys, now=None, days=8: calls.append(1) or list(EVENTS))
    monkeypatch.setattr(nano, "_WEEK", {"at": 0.0, "events": None})
    assert len(nano.kept_week({}, NOW)) == 3 and len(nano.kept_week({}, NOW)) == 3
    assert calls == [1]
    nano.forget_week()
    nano.kept_week({}, NOW)
    assert calls == [1, 1]
    assert [e["title"] for e in nano.fresh_week({}, NOW, 3)] == ["Dentist", "Date"]


# ---------- music, lights, wall, widget ----------

def test_music_volume_to_a_number(monkeypatch):
    m = _load("room_music")
    monkeypatch.setattr(m, "_volume", 70)
    monkeypatch.setattr(m, "playing", lambda: False)
    assert m.handle("set the volume to 15") == "Volume 15, sir."
    assert m.handle("set volume to 30 percent") == "Volume 30, sir."
    monkeypatch.setattr(m, "play_playlist", lambda name, shuffle=False: name)
    assert m.handle("play something by Drake") == "drake songs"


def test_lights_a_bit(monkeypatch):
    govee = _load("govee")
    sent = []
    monkeypatch.setattr(govee, "lan_send", lambda cmd, data: sent.append((cmd, data)) or True)
    monkeypatch.setattr(govee, "_set", {"on": True, "level": 60})
    assert govee.handle("dim the lights a bit", "") == "Light at 40 percent, sir."
    assert govee.handle("brighter", "") == "Light at 60 percent, sir."
    assert govee.handle("are the lights on", "") == "The light is on, sir, at 60 percent."
    assert govee.parse("dim the lights") == ("brightness", 30)
    monkeypatch.setitem(govee._last, "at", 0.0)
    assert govee.parse("brighter") is None


def test_wall_words():
    wall = _load("skills.projector_wall")
    assert wall.parse("dim the wall") == ("wall_scene", {"action": "dim"})
    assert wall.parse("put a clock on the wall") == ("wall_scene", {"action": "show", "scene": "clock"})
    assert wall.parse("change the scene") is None
    assert wall.parse("change the scene", showing=True) == ("wall_scene", {"action": "next"})
    assert wall.parse("make it night", showing=True)[1]["action"] == "command"


def test_widget_says_which_day():
    w = _load("widget")
    assert w.summary({}, EVENTS[1:2], now=NOW)["next"] == "Date Thu at 2:00 PM"
    assert w.summary({}, EVENTS[:1], now=NOW)["next"] == "Dentist at 9:00 AM"


def test_pc_timers_survive_a_restart():
    from skills import timers
    timers.set_alarm({"time": "07:00", "label": "school"})
    for t in timers._timers.values():
        t["timer"].cancel()
    timers._timers.clear()  # the restart
    assert timers.restore() == 1
    assert "school" in timers.list_timers()
    assert timers.cancel_timer({"label": "all"}) == "Cancelled 1."
    assert timers.restore() == 0


def test_pc_sends_wall_scenes_to_the_hub(monkeypatch):
    import room_hub
    from skills import projector, projector_wall
    sent = []
    monkeypatch.setattr(projector, "on_hub", lambda: True)
    monkeypatch.setattr(room_hub, "projector", lambda tool, args: sent.append((tool, args)) or "Aurora on the wall.")
    assert projector_wall.wall_scene({"action": "next"}) == "Aurora on the wall."
    assert sent == [("wall_scene", {"action": "next"})]


def test_stop_ends_a_ringing_alarm(nano):
    nano._rang[0] = (NOW, "wake me at 7")
    assert say(nano, "i'm up") == "Okay sir, alarm off."


def test_widget_timer_names_are_short():
    import hub_timers
    assert [hub_timers.short(x) for x in ("set a pasta timer for 9 minutes", "set a timer for 30 minutes",
                                          "remind me on friday at 5 to call mom", "", None)] == \
        ["pasta timer", "timer", "call mom", "timer", "timer"]


def test_music_words_with_nothing_playing(monkeypatch):
    import room_music
    monkeypatch.setattr(room_music, "playing", lambda: False)
    for t in ("next song", "skip", "pause the music", "resume the music", "what's playing", "what is playing"):
        assert room_music.idle(t) == "Nothing's playing, sir.", t
    for t in ("next", "go back", "continue", "what is my next event", "hold it"):
        assert room_music.idle(t) is None, t
    monkeypatch.setattr(room_music, "playing", lambda: True)
    assert room_music.idle("next song") is None


def test_music_gesture_is_silent_when_nothing_plays(monkeypatch):
    import nano_hub as nano
    hub, asked = nano.Hub.__new__(nano.Hub), []
    hub.pc = type("P", (), {"up": staticmethod(lambda: False)})()
    hub.voice = type("V", (), {"say": staticmethod(asked.append)})()
    monkeypatch.setattr(hub, "answer", lambda t, src: asked.append(t))
    monkeypatch.setattr(nano.music, "playing", lambda: False)
    assert not any(hub._kit_action(a) for a in ("next", "previous", "volume_up", "play_pause")) and not asked
    monkeypatch.setattr(nano.music, "playing", lambda: True)
    assert hub._kit_action("next") and asked == ["next song"]


def test_lights_skip_the_lan_search_once_the_cloud_works(monkeypatch):
    import govee
    scans, ok = [], [True]
    monkeypatch.delenv("GOVEE_IP", raising=False)
    monkeypatch.setattr(govee, "_found", {"ip": None, "at": 0.0, "rest": 0.0})
    monkeypatch.setattr(govee, "_set", {"on": None, "level": None, "at": 0.0})
    monkeypatch.setattr(govee, "scan", lambda wait=2.0: scans.append(1))
    monkeypatch.setattr(govee, "cloud_send", lambda *a: ok[0])
    monkeypatch.setattr(govee, "cloud_did_it", lambda *a: False)
    monkeypatch.setattr(govee, "cloud_state", lambda k: {"powerSwitch": 0, "brightness": 90})  # stale
    assert govee.control("brightness", 50, "k") == "Light at 50 percent, sir."
    assert govee.control("step", -20, "k") == "Light at 30 percent, sir."
    assert govee.control("state", key="k") == "The light is on, sir, at 30 percent." and len(scans) == 1
    ok[0] = False  # the cloud stopped working: search the network again
    govee.control("off", key="k")
    govee.control("off", key="k")
    assert len(scans) == 2
