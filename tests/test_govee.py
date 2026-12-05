"""Govee light: plain commands parse with no model, and LAN beats the cloud."""
import importlib.util
import json
import os

import govee
from brain import offline

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_parse_on_off():
    for said, want in [("turn off the light", "off"), ("lights on", "on"), ("close the light", "off"),
                       ("open the light", "on"), ("Jarvis, turn the lights off please", "off"),
                       ("switch on my bedroom light", "on")]:
        assert govee.parse(said) == (want, None), said


def test_parse_brightness_and_colour():
    assert govee.parse("dim the light to 30%") == ("brightness", 30)
    assert govee.parse("set the light brightness to 80") == ("brightness", 80)
    assert govee.parse("make the light blue") == ("colour", "blue")
    assert govee.parse("light to warm white") == ("colour", "warm white")


def test_not_light_commands():
    for said in ("turn off the pc", "what's the weather", "open spotify", "turn on the desk lamp",
                 "why is the light flickering"):
        assert govee.parse(said) is None, said


def test_offline_router_skips_the_model():
    assert offline._command(offline._clean("close the light")) == ("light", {"action": "off"})
    assert offline._command(offline._clean("open the light")) == ("light", {"action": "on"})


def test_lan_first(monkeypatch):
    sent = []
    monkeypatch.setattr(govee, "lan_send", lambda cmd, data: sent.append((cmd, data)) or True)
    monkeypatch.setattr(govee, "cloud_send", lambda *a: (_ for _ in ()).throw(AssertionError("cloud")))
    assert govee.control("off", key="k") == "Light off, sir."
    assert sent == [("turn", {"value": 0})]


def test_cloud_fallback(monkeypatch):
    monkeypatch.setattr(govee, "lan_send", lambda cmd, data: False)
    calls = []
    monkeypatch.setattr(govee, "cloud_send", lambda key, *a: calls.append(a) or True)
    assert govee.control("colour", "red", key="k") == "Light set to red, sir."
    assert calls == [("color_setting", "colorRgb", 0xFF0000)]


def test_no_light_found(monkeypatch):
    monkeypatch.setattr(govee, "lan_send", lambda cmd, data: False)
    assert "LAN Control" in govee.control("on", key="")


def test_lan_message_format(monkeypatch):
    out = []

    class Sock:
        def sendto(self, data, addr):
            out.append((json.loads(data.decode()), addr))

        def close(self):
            pass

    monkeypatch.setenv("GOVEE_IP", "192.168.1.50")
    monkeypatch.setattr(govee, "_udp", Sock)
    assert govee.lan_send("turn", {"value": 1})
    assert out == [({"msg": {"cmd": "turn", "data": {"value": 1}}}, ("192.168.1.50", 4003))]


def test_hub_fixed_command_switches_light(monkeypatch):
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    nano = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nano)
    monkeypatch.setattr(nano.govee, "lan_send", lambda cmd, data: True)
    assert nano.fixed_command("hey jarvis lights off") == "Light off, sir."


def test_light_tool_offered_to_small_models():
    import skills
    assert "light" in skills.pick_tools("can you turn my govee lights purple and slowly fade")


def test_cloud_timeout_but_light_switched(monkeypatch):
    """Cloud timed out but the light really went off: say done, not 'didn't answer'."""
    monkeypatch.setattr(govee, "lan_send", lambda cmd, data: False)
    monkeypatch.setattr(govee.time, "sleep", lambda s: None)
    monkeypatch.setattr(govee, "cloud_send", lambda *a: (_ for _ in ()).throw(TimeoutError("read timed out")))
    monkeypatch.setattr(govee, "cloud_state", lambda key: {"powerSwitch": 0})
    assert govee.control("off", key="k") == "Light off, sir."


def test_cloud_really_failed(monkeypatch):
    monkeypatch.setattr(govee, "lan_send", lambda cmd, data: False)
    monkeypatch.setattr(govee.time, "sleep", lambda s: None)
    monkeypatch.setattr(govee, "cloud_send", lambda *a: False)
    monkeypatch.setattr(govee, "cloud_state", lambda key: {"powerSwitch": 1})
    assert govee.control("off", key="k") == "The light didn't answer, sir."
