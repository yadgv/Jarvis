"""Dec 15: app Timers sheet / "now" line read /live timers; /live used to crash while a timer ran."""
import importlib.util
import os
import sys
import time
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_running_timers_with_datetimes_soonest_first():
    nano = _load("nano_hub")
    now = time.time()
    del nano._timers[:]
    try:
        assert nano.fixed_command("set a timer for 10 minutes", now=datetime.fromtimestamp(now))
        assert nano.fixed_command("remind me in 2 minutes to stir the pot", now=datetime.fromtimestamp(now))
        nano._timers.append((datetime.fromtimestamp(now) - timedelta(minutes=1), "old one"))
        got = nano.running_timers(now)
        assert [g[0] for g in got] == ["remind me in 2 minutes to stir the pot", "set a timer for 10 minutes"]
        assert 115 <= got[0][1] <= 120 and 595 <= got[1][1] <= 600
    finally:
        del nano._timers[:]


def test_app_has_timers_pins_and_now_line():
    with open(os.path.join(ROOT, "hub", "phone_web", "index.html"), encoding="utf-8") as f:
        page = f.read()
    for needle in ('id="timerSheet"', 'id="pinSheet"', 'id="today"', 'id="timerBtn"', 'id="pinBtn"', "hikari_pins"):
        assert needle in page, needle
    with open(os.path.join(ROOT, "hub", "phone_web", "stats.html"), encoding="utf-8") as f:
        assert 'id="highlights"' in f.read()
