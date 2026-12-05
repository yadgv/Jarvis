"""Hub alerts (mic off, errors): the store, the OLED alert screen, and /live."""
import ast
import importlib
import os
import sys
from datetime import datetime

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOW = datetime(2026, 12, 2, 9, 30)
sys.path.insert(0, os.path.join(ROOT, "hub"))


def test_alerts_is_python_38():
    with open(os.path.join(ROOT, "hub", "alerts.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_set_clear_and_expire():
    alerts = importlib.import_module("alerts")
    now = [100.0]
    a = alerts.Alerts(clock=lambda: now[0])
    assert a.active() == [] and a.newest_at() == 0
    a.set("mic", "Mic off")
    now[0] = 101
    a.set("error", "No internet", ttl=10)
    assert a.texts() == ["No internet", "Mic off"]
    assert a.newest_at() == 101
    now[0] = 105
    a.set("error", "No internet", ttl=10)  # a repeat refreshes, doesn't pop up again
    assert a.newest_at() == 101
    now[0] = 116
    assert a.texts() == ["Mic off"]
    a.clear("mic")
    a.clear("nothing")
    assert a.active() == []


def _oled():
    pytest.importorskip("PIL")
    pytest.importorskip("numpy")
    return importlib.import_module("oled")


def test_alert_screen_only_when_there_are_alerts():
    oled = _oled()
    fonts = oled.load_fonts()
    t = oled.IDLE_EYES + oled.IDLE_CLOCK + 1.0  # past the clock: the alert turn, if any
    plain = oled.frame("idle", now=NOW, t=t, fonts=fonts)
    assert plain.tobytes() == oled.frame("idle", now=NOW, t=t % (oled.IDLE_EYES + oled.IDLE_CLOCK),
                                         fonts=fonts).tobytes()
    alert = oled.frame("idle", now=NOW, t=t, fonts=fonts, alerts=["Mic off"])
    clock = oled.frame("idle", now=NOW, t=oled.IDLE_EYES + 1.0, fonts=fonts, alerts=["Mic off"])
    assert alert.tobytes() not in (plain.tobytes(), clock.tobytes())
    # a new alert pops up at once, but never over listening/speaking
    assert oled.frame("idle", now=NOW, t=1.0, fonts=fonts, alerts=["Mic off"], pop=True).tobytes() == alert.tobytes()
    assert oled.frame("speaking", "hi", now=NOW, t=1.0, fonts=fonts, alerts=["Mic off"], pop=True).tobytes() \
        == oled.frame("speaking", "hi", now=NOW, t=1.0, fonts=fonts).tobytes()


def test_hub_wires_alerts_into_live_and_mic_problems():
    with open(os.path.join(ROOT, "hub", "nano_hub.py")) as f:
        src = f.read()
    assert '"alerts": alerts.texts()' in src
    assert 'alerts.set("mic"' in src and 'alerts.clear("mic")' in src
