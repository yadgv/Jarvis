"""Dec 15 hub wave: Groq hearing budget, power/heat guard, offline sums, fewer permission asks."""
import importlib.util
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class R:
    def __init__(self, body=None, status=200):
        self.ok, self.status_code, self.body, self.text = status == 200, status, body or {}, ""
        self.headers = {}

    def json(self):
        return self.body


# --- Groq budget -------------------------------------------------------------------------------------------

def test_budget_counts_rolls_over_and_persists(tmp_path):
    stt = _load("hub_stt")
    day = ["2026-12-15"]
    path = str(tmp_path / "b.json")
    b = stt.Budget(path, day_limit=100, today=lambda: day[0])
    for _ in range(50):
        b.spend()
    assert not b.spot_ok() and not b.saving()
    assert stt.Budget(path, day_limit=100, today=lambda: day[0]).used == 50  # a restart remembers
    for _ in range(35):
        b.spend()
    assert b.saving()
    day[0] = "2026-12-16"
    assert b.spot_ok() and b.used == 0


def _nano(monkeypatch, used, helper=None, local=False):
    nano = _load("nano_hub")
    urls = []

    def post(url, **k):
        urls.append(url)
        return R({"text": "groq heard", "result": {"text": "cloudflare heard"}})

    monkeypatch.setattr(nano.requests, "post", post)
    monkeypatch.setattr(nano.hub_stt.requests, "post", post)
    monkeypatch.setattr(nano, "_local_stt_ok", lambda: local)
    monkeypatch.setattr(nano, "_HELPER", [helper])
    monkeypatch.setattr(nano, "_stt_rest", [0.0])
    budget = nano.hub_stt.Budget(None, day_limit=100)
    budget.used = used
    monkeypatch.setattr(nano, "_STT_BUDGET", budget)
    monkeypatch.setattr(nano, "_SPOT_BUDGET", budget)
    return nano, urls


KEYS = {"GROQ_API_KEY": "g", "CLOUDFLARE_API_TOKEN": "c", "CLOUDFLARE_ACCOUNT_ID": "a"}
CLIP = np.zeros(1600, dtype=np.int16)


def test_spots_go_to_the_helper_before_groq(monkeypatch):
    class Helper:
        def can(self, what):
            return True

        def stt(self, wav):
            return "Hikari"

    nano, urls = _nano(monkeypatch, 0, helper=Helper())
    assert nano.transcribe(CLIP, KEYS, spot=True) == "Hikari"
    assert urls == []


def test_spots_stop_using_groq_past_half_the_day(monkeypatch):
    nano, urls = _nano(monkeypatch, 60)
    assert nano.transcribe(CLIP, KEYS, spot=True) == "cloudflare heard"
    assert not any("groq" in u for u in urls)
    nano, urls = _nano(monkeypatch, 10)
    assert nano.transcribe(CLIP, KEYS, spot=True) == "groq heard"


def test_requests_keep_groq_until_nearly_out_then_try_it_last(monkeypatch):
    nano, urls = _nano(monkeypatch, 60)
    assert nano.transcribe(CLIP, KEYS) == "groq heard"
    nano, urls = _nano(monkeypatch, 90)
    assert nano.transcribe(CLIP, KEYS) == "cloudflare heard" and "groq" not in urls[0]


def test_eco_uses_tiny():
    stt = _load("hub_stt")
    assert stt.local_model({}) in ("base.en", "tiny.en")
    stt.ECO[0] = True
    assert stt.local_model({}) == "tiny.en"


# --- power guard -------------------------------------------------------------------------------------------

def test_power_guard_steps_down_fast_and_up_slowly():
    pg = _load("power_guard")
    now = [0.0]
    reading = {"mV": "5050", "temps": {"CPU-therm": 50.0, "PMIC-Die": 100.0}, "events": []}
    applied, said = [], []
    g = pg.Guard(lambda lvl, why: applied.append(lvl), log=lambda *a: None, read=lambda: reading,
                 say=said.append, clock=lambda: now[0])
    assert g.tick() == "full"  # the PMIC's fixed 100 C is ignored
    reading["mV"] = "4600"
    assert g.tick() == "eco"
    reading["temps"]["CPU-therm"] = 90.0
    assert g.tick() == "cool" and said
    reading.update(mV="5100", temps={"CPU-therm": 45.0})
    now[0] += 60
    assert g.tick() == "cool"  # not yet calm long enough
    now[0] += pg.CALM_S
    assert g.tick() == "full"
    assert applied == ["eco", "cool", "full"]


def test_power_guard_new_kernel_warning_only_counts_once():
    pg = _load("power_guard")
    reading = {"mV": "5000", "temps": {}, "events": ["soctherm: OC ALARM"]}
    g = pg.Guard(lambda *a: None, log=lambda *a: None, read=lambda: reading, clock=lambda: 0.0)
    assert g.tick() == "eco"
    assert pg.want(reading, []) == ("full", "")


def test_power_guard_never_raises():
    pg = _load("power_guard")

    def boom():
        raise OSError("no sysfs")
    assert pg.Guard(lambda *a: None, log=lambda *a: None, read=boom).tick() == "full"


# --- offline sums ------------------------------------------------------------------------------------------

def test_offline_math():
    m = _load("offline_math")
    assert m.answer("what's 12 times 7") == "12 times 7 is 84, sir."
    assert m.answer("15 percent of 80") == "15 percent of 80 is 12, sir."
    assert m.answer("square root of 81") == "The square root of 81 is 9, sir."
    assert m.answer("convert 5 miles to km") == "5 miles is 8.05 kilometres, sir."
    assert m.answer("100 c to f") == "100 Celsius is 212 Fahrenheit, sir."
    assert m.answer("2 to the power of 10").endswith("1024, sir.")
    for not_math in ("turn the lights on", "what time is it", "set a timer for 5 minutes", "what is 3 and 4",
                     "play 21 savage", "9 to 5 by dolly parton", "10 ** 1000000", "1/0"):
        assert m.answer(not_math) is None, not_math


def test_hub_fixed_command_does_sums_offline():
    nano = _load("nano_hub")
    assert nano.fixed_command("what's 6 times 7") == "6 times 7 is 42, sir."


# --- fewer asks ---------------------------------------------------------------------------------------------

def test_fewer_permission_asks():
    from skills import email_reader as er
    from skills import windows_control as wc
    assert wc._window_ask({"action": "close", "name": "Notepad"}) == ""
    assert wc._close_app_ask({"name": "chrome"}) == ""
    assert "force-close" in wc._close_app_ask({"name": "chrome", "force": True})
    assert wc._power_ask({"action": "sleep"}) == ""
    assert wc._power_ask({"action": "shut_down", "minutes": 30}) == ""
    assert "shut down" in wc._power_ask({"action": "shut_down"})
    assert wc._apps_ask({"action": "upgrade", "id": "VideoLAN.VLC"}) == ""
    assert "install" in wc._apps_ask({"action": "install", "id": "VideoLAN.VLC"})
    assert er._action_ask({"action": "trash", "search": "amazon"}) == ""
    assert "trash" in er._action_ask({"action": "trash", "search": "amazon", "all": True})
    assert er._action_ask({"action": "archive", "search": "promo", "all": True}) == ""


def test_power_guard_ignores_soctherm_boot_lines():
    pg = _load("power_guard")
    boot = ("tegra_soctherm 700e2000.soctherm: thermtrip: will shut down when cpu reaches 102500 mC\n"
            "soctherm: throttle-cfgs: heavy throttle configured\n")
    assert pg.alarms(boot) == []
    assert pg.alarms("soctherm: OC ALARM 0x1") and pg.alarms("Under-voltage detected")


def test_oc_alarm_alone_is_the_current_limiter_no_warning():
    """Dec 21: hundreds of 'soctherm: OC ALARM' an evening on a strong supply, only under GPU load: the Nano's
    own current limiter. Eco still kicks in, but no OLED/phone warning."""
    pg = _load("power_guard")
    assert pg.current_limit_only(["Dec 21 kernel: soctherm: OC ALARM 0x00000001"])
    assert not pg.current_limit_only(["kernel: under-voltage detected", "soctherm: OC ALARM 0x1"])
    assert pg.quiet_reason("power warning: Dec 21 10:28:01 kernel: soctherm: OC ALARM 0x00000001")
    assert not pg.quiet_reason("input 4.60 V")
