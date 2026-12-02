"""Dec 2: personality, the hub using his facts, and the Stats page (stats_log + /stats)."""
import importlib.util
import json
import os
import time
import urllib.error
import urllib.request

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, *path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stats_log_summary(tmp_path):
    import stats_log
    path = str(tmp_path / "r.jsonl")
    now = time.time()
    stats_log.record(path, {"t": now, "dev": "hub", "q": "what's the weather", "models": {"Groq x": [100, 20]}, "ms": 900})
    stats_log.record(path, {"t": now, "dev": "pc", "q": "What's the weather?", "models": {"Claude y": [1000, 50]}, "ms": 4000})
    stats_log.record(path, {"t": now, "dev": "pc", "q": "lights off", "models": {}, "ms": 50, "nomodel": True})
    stats_log.record(path, {"t": now - 40 * 86400, "dev": "pc", "q": "old", "models": {}, "ms": 1})
    with open(path, "a") as f:
        f.write("not json\n")
    s = stats_log.summarize(stats_log.load(path, 30))
    assert s["requests"] == 3 and s["tokens"] == 1170 and s["no_model"] == 1
    assert s["days"][-1]["claude"] == 1050
    assert dict(s["devices"]) == {"pc": 2, "hub": 1}
    assert s["faq"][0][1] == 2  # both weather questions count as one
    assert s["slowest"][0] == ["What's the weather?", 4000]


def test_pc_usage_logs_each_request(tmp_path, monkeypatch):
    import config
    from brain import usage
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    usage.begin("plan my week", "telegram")
    usage.add("Groq openai/gpt-oss-120b", 300, 40)
    usage.end()
    usage.begin("lights on")
    usage.saved("direct command")
    usage.end()
    s = usage.stats()
    assert s["requests"] == 2 and dict(s["models"]) == {"Groq openai/gpt-oss-120b": 1}
    assert dict(s["devices"]) == {"telegram": 1, "pc": 1} and s["no_model"] == 1


def test_personality_in_both_prompts():
    import config
    assert "better way" in config.SYSTEM_PROMPT and "never nag" in config.SYSTEM_PROMPT
    nano = _load("nano_hub", ("hub", "nano_hub.py"))
    assert nano.PERSONA in nano.SYSTEM


def test_hub_picks_matching_facts():
    nano = _load("nano_hub", ("hub", "nano_hub.py"))
    facts = ["Ziad's sister is Mariam", "He has a calculus exam on Friday", "He likes slow R&B", "His car is a Civic"]
    assert nano.relevant_facts(facts, "remind me to study for my exam") == ["He has a calculus exam on Friday"]
    assert nano.relevant_facts(facts, "what time is it") == []


def test_stats_needs_the_token(tmp_path):
    m = _load("phone_api", ("hub", "phone_api.py"))
    asked = []
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "ok", lambda *a: None, port=0,
                  stats=lambda days: asked.append(days) or {"requests": 3})
    url = "http://127.0.0.1:{}/stats?days=30".format(srv.server_address[1])
    try:
        req = urllib.request.Request(url, headers={"Authorization": "Bearer tok"})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert json.loads(r.read()) == {"requests": 3} and asked == [30]
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer no"}), timeout=5)
        assert e.value.code == 401
        with urllib.request.urlopen(url.replace("/stats?days=30", "/stats.html"), timeout=5) as r:
            assert b"Frequently asked" in r.read()
    finally:
        srv.shutdown()


def test_hub_logs_its_own_answers_not_the_pcs(tmp_path, monkeypatch):
    nano = _load("nano_hub", ("hub", "nano_hub.py"))
    monkeypatch.setattr(nano, "STATS_FILE", str(tmp_path / "r.jsonl"))
    hub = nano.Hub.__new__(nano.Hub)
    hub.brain = type("B", (), {"used": {}})()
    hub._answer = lambda text: "fine"
    hub.answer("how are you")
    def via_pc(text):
        hub.via_pc = True
        return "from pc"
    hub._answer = via_pc
    hub.answer("open chrome")
    lines = [json.loads(x) for x in open(str(tmp_path / "r.jsonl"))]
    assert [x["q"] for x in lines] == ["how are you"] and lines[0]["dev"] == "hub"


def test_stats_extra_numbers(tmp_path):
    import stats_log
    now = time.time()
    day = 86400
    entries = [{"t": now - 2 * day, "dev": "pc", "q": "a", "models": {"Groq x": [10, 5]}, "ms": 1000},
               {"t": now - day, "dev": "hub", "q": "b", "models": {"Claude y": [100, 0]}, "ms": 3000},
               {"t": now, "dev": "hub", "q": "c", "models": {}, "ms": 200, "nomodel": True},
               {"t": now, "dev": "hub", "q": "d", "models": {"Groq x": [5, 0]}, "ms": 400}]
    s = stats_log.summarize(entries, now=now)
    assert s["today"] == 2 and s["streak"] == 3 and s["active_days"] == 3
    assert s["claude_requests"] == 1 and s["free_pct"] == 75
    assert s["avg_ms"] == 1150 and s["median_ms"] == 1000 and s["tokens_per_request"] == 30
    assert s["model_tokens"][0] == ("Claude y", 100) and s["model_speed"][0] == ["Groq x", 700]
    assert sum(s["weekdays"]) == 4 and s["busiest_day"][1] == 2
    assert stats_log.summarize([])["free_pct"] == 100


def test_hub_stats_has_live_status(tmp_path, monkeypatch):
    nano = _load("nano_hub", ("hub", "nano_hub.py"))
    monkeypatch.setattr(nano, "STATS_FILE", str(tmp_path / "r.jsonl"))
    hub = nano.Hub.__new__(nano.Hub)
    hub.started = time.time() - 125
    hub.pc = type("P", (), {"is_up": True, "stats": lambda self: []})()
    monkeypatch.setattr(nano, "_timers", [(time.time() + 90, "pasta")])
    live = hub.stats(7)["live"]
    assert live["pc_online"] is True and 120 <= live["hub_up_s"] <= 130
    assert live["timers"][0][0] == "pasta" and 80 <= live["timers"][0][1] <= 90


def test_live_endpoint_is_fresh(tmp_path):
    m = _load("phone_api", ("hub", "phone_api.py"))
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "ok", lambda *a: None, port=0,
                  live=lambda: {"pc_online": True})
    url = "http://127.0.0.1:{}/live".format(srv.server_address[1])
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer tok"}), timeout=5) as r:
            assert json.loads(r.read()) == {"pc_online": True}
            assert r.headers["Cache-Control"] == "no-store"
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(url, timeout=5)
        assert e.value.code == 401
    finally:
        srv.shutdown()


def test_hub_caches_pc_log(tmp_path, monkeypatch):
    nano = _load("nano_hub", ("hub", "nano_hub.py"))
    monkeypatch.setattr(nano, "STATS_FILE", str(tmp_path / "r.jsonl"))
    calls = []
    hub = nano.Hub.__new__(nano.Hub)
    hub.pc = type("P", (), {"is_up": False, "stats": lambda self: calls.append(1) or []})()
    hub.stats(7)
    hub.stats(7)
    assert len(calls) == 1


def test_pc_marked_off_only_after_two_misses(monkeypatch):
    nano = _load("nano_hub", ("hub", "nano_hub.py"))
    pc = nano.PC.__new__(nano.PC)
    answers = [True, False, False, True]
    pc._up = lambda: answers.pop(0)
    assert pc.check() is True
    assert pc.check() is True   # one miss: still on
    assert pc.check() is False  # two in a row: off
    assert pc.check() is True


def test_phone_app_has_png_icons(tmp_path):
    m = _load("phone_api", ("hub", "phone_api.py"))
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "ok", lambda *a: None, port=0)
    try:
        url = "http://127.0.0.1:{}/".format(srv.server_address[1])
        with urllib.request.urlopen(url + "icon-180.png", timeout=5) as r:
            assert r.read(8) == b"\x89PNG\r\n\x1a\n"
        with urllib.request.urlopen(url, timeout=5) as r:
            assert b'apple-touch-icon" href="/icon-180.png"' in r.read()
    finally:
        srv.shutdown()


def test_pc_heartbeat_marks_pc_on(tmp_path, monkeypatch):
    nano = _load("nano_hub", ("hub", "nano_hub.py"))
    monkeypatch.setattr(nano, "save_state", lambda s: None)
    pc = nano.PC.__new__(nano.PC)
    pc.state, pc.addr, pc.port = {"token": "pair-tok"}, "10.0.0.5", 47330
    pc._up = lambda: False  # pings blocked (Windows firewall)
    assert pc.heard_from("wrong", "10.0.0.9") is False and pc.addr == "10.0.0.5"
    assert pc.heard_from("pair-tok", "10.0.0.9") is True
    assert pc.addr == "10.0.0.9" and pc.up() is True and pc.check() is True
    pc.heartbeat_at = 0
    pc.check(); pc.check()
    assert pc.up() is False


def test_phone_api_pc_alive_route(tmp_path):
    m = _load("phone_api", ("hub", "phone_api.py"))
    heard = []
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "ok", lambda *a: None, port=0,
                  pc_alive=lambda tok, ip: heard.append((tok, ip)) or tok == "pair")
    url = "http://127.0.0.1:{}/pc-alive".format(srv.server_address[1])
    try:
        req = urllib.request.Request(url, data=b"{}", headers={"X-Hub-Token": "pair"})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert json.loads(r.read()) == {"ok": True}
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(url, data=b"{}", headers={"X-Hub-Token": "x"}), timeout=5)
        assert e.value.code == 401 and heard[0] == ("pair", "127.0.0.1")
    finally:
        srv.shutdown()


def test_pc_sends_heartbeat_to_hub(tmp_path, monkeypatch):
    import config
    import room_hub
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    assert room_hub.heartbeat_once() is False  # not paired, no hub address
    room_hub._save({"id": "h", "token": "pair"})
    room_hub.remember_hub("127.0.0.1")
    assert room_hub.hub_address() == "127.0.0.1"
    m = _load("phone_api", ("hub", "phone_api.py"))
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "ok", lambda *a: None, port=0,
                  pc_alive=lambda tok, ip: tok == "pair")
    monkeypatch.setattr(room_hub, "HUB_PHONE_PORT", srv.server_address[1])
    try:
        assert room_hub.heartbeat_once() is True
    finally:
        srv.shutdown()
