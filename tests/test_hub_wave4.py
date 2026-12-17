"""Dec 16 hub wave 4: light at a set time (not a plain timer), alarms and 'remind me at', one-timer cancel,
hub temperature, app Lights sheet."""
import importlib.util
import os
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


NOW = datetime(2026, 12, 16, 18, 13)


def test_later_clock_and_strip():
    later = _load("later")
    assert later.clock("lights off at 11 pm", NOW) == datetime(2026, 12, 16, 23, 0)
    assert later.clock("remind me at 7 to call mom", NOW) == datetime(2026, 12, 16, 19, 0)
    assert later.clock("wake me at 7", NOW) == datetime(2026, 12, 17, 7, 0)
    assert later.clock("set an alarm for 6:45 tomorrow", NOW) == datetime(2026, 12, 17, 6, 45)
    assert later.clock("set a timer for 5", NOW) is None
    assert later.strip_time("turn the lights off in 2 hours") == "turn the lights off"
    assert later.strip_time("lights off at 11 pm") == "lights off"


def test_light_later_schedules_the_light_not_a_plain_timer(monkeypatch):
    nano = _load("nano_hub")
    done = []
    monkeypatch.setattr(nano.govee, "control", lambda a, v=None, k=None: done.append((a, v)) or "ok")
    monkeypatch.setattr(nano, "_ring", lambda *a, **k: None)  # NOW is fixed: on a later real day the ring fired at once
    del nano._timers[:]
    try:
        assert nano.fixed_command("turn the lights off in 5 hours", now=NOW) == \
            "Okay sir, I'll turn the lights off at 11:13 PM."
        assert nano.fixed_command("set the lights to 30% at 9 pm", now=NOW) == \
            "Okay sir, I'll set the lights to 30% at 9:00 PM."
        assert done == []  # nothing switched now
        labels = [x[1] for x in nano._timers]
        assert labels == ["lights off", "lights to 30%"]
        assert nano.cancel_timer("lights off") == 1
        assert [x[1] for x in nano._timers] == ["lights to 30%"]
    finally:
        del nano._timers[:]


def test_alarm_and_remind_at():
    nano = _load("nano_hub")
    del nano._timers[:]
    try:
        assert nano.fixed_command("wake me at 7", now=NOW) == "Alarm set for tomorrow at 7:00 AM, sir."
        assert nano.fixed_command("remind me at 7:30 pm to call mom", now=NOW) == \
            "I'll remind you at 7:30 PM to call mom, sir."
        assert nano.reminder_text("remind me at 7:30 pm to call mom") == "call mom"
        assert nano.fixed_command("set a timer for 5 minutes", now=NOW).startswith("Timer set for 5 minutes")
    finally:
        del nano._timers[:]


def test_hub_temperature_answer():
    nano = _load("nano_hub")
    assert nano.POWER_ASK.search("what's the hub temperature")
    assert nano.POWER_ASK.search("how hot are you")
    pg = _load("power_guard")
    g = pg.Guard(apply=lambda *a: None, log=lambda *a: None,
                 read=lambda: {"mV": 5000, "temps": {"CPU-therm": 52.5, "PMIC-Die": 100}, "events": []})
    g.tick()
    assert g.status() == "Running at full power, sir. The hottest part is 52 C."


def test_app_has_lights_sheet_and_timer_cancel():
    with open(os.path.join(ROOT, "hub", "phone_web", "index.html"), encoding="utf-8") as f:
        page = f.read()
    for needle in ('id="lightSheet"', 'id="lightBtn"', 'id="remAt"', "/timers", "cancelTimer"):
        assert needle in page, needle
    with open(os.path.join(ROOT, "hub", "nano_hub.py"), encoding="utf-8") as f:
        assert '"POST /timers"' in f.read()
