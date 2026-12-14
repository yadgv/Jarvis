"""Hub self-check (hub/health.py) and its trip through the PC heartbeat (room_hub.log_health)."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hub"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import health  # noqa: E402
import room_hub  # noqa: E402


def test_report_never_raises_and_has_keys():
    r = health.report(force=True)
    for k in ("power", "power_events", "temps", "mics", "hearing", "uptime_h"):
        assert k in r
    json.dumps(r)


def test_grep_keeps_last_matches():
    text = "boot\nunder-voltage detected\nok\nsoctherm: OC alarm\n"
    assert health._grep(text, health.POWER_WORDS, 5) == ["under-voltage detected", "soctherm: OC alarm"]


def test_log_health_logs_changes_once(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(room_hub.config, "MEMORY_DIR", str(tmp_path))
    room_hub._health_seen.clear()
    h = {"power": {"mW": "4200"}, "power_events": ["under-voltage detected"], "hearing": ["Groq Whisper 429"]}
    room_hub.log_health(h)
    out = capsys.readouterr().out
    assert "[hub health] power" in out and "power warning" in out and "Groq Whisper" in out
    room_hub.log_health({"power": {"mW": "4200"}})
    assert "[hub health] power:" not in capsys.readouterr().out
    assert (tmp_path / "hub_health.json").exists()
