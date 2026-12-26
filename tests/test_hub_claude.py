import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hub"))
import hub_claude  # noqa: E402


def _runner(tmp_path, body):
    r = tmp_path / "claude"
    r.write_text("#!/bin/sh\n" + body + "\n")
    r.chmod(0o755)
    return str(r)


def test_not_set_up_says_why(tmp_path):
    reply, why = hub_claude.ask("hi", {}, runner=str(tmp_path / "none"), usage_path=str(tmp_path / "u.json"))
    assert reply is None and "isn't set up" in why


def test_way_prefers_cli_then_api(tmp_path):
    assert hub_claude.way({"ANTHROPIC_API_KEY": "k"}, runner=str(tmp_path / "none")) == "api"
    if os.name != "nt":
        assert hub_claude.way({"ANTHROPIC_API_KEY": "k"}, runner=_runner(tmp_path, "echo hi")) == "cli"


def test_cli_reply_counts_toward_the_cap(tmp_path):
    if os.name == "nt":
        return
    u = str(tmp_path / "u.json")
    reply, why = hub_claude.ask("think hard", {}, runner=_runner(tmp_path, "echo 'Yes, sir.'"), usage_path=u)
    assert reply == "Yes, sir." and why is None
    assert json.load(open(u))["calls"] == 1


def test_monthly_cap_stops_it(tmp_path):
    u = tmp_path / "u.json"
    u.write_text(json.dumps({"month": hub_claude._month(), "calls": 3, "usd": 0}))
    reply, why = hub_claude.ask("x", {"ANTHROPIC_API_KEY": "k", "HUB_CLAUDE_MONTHLY_CALLS": "3"},
                                runner=str(tmp_path / "none"), usage_path=str(u))
    assert reply is None and "cap" in why


def test_api_budget_and_new_month(tmp_path):
    u = tmp_path / "u.json"
    u.write_text(json.dumps({"month": hub_claude._month(), "calls": 0, "usd": 5.0}))
    assert "budget" in hub_claude.over_cap({}, hub_claude.usage(str(u)), "api")
    u.write_text(json.dumps({"month": "1999-01", "calls": 99, "usd": 99}))
    assert hub_claude.usage(str(u))["calls"] == 0


def test_failure_falls_back_quietly(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise OSError("no network")
    monkeypatch.setattr(hub_claude, "_api", boom)
    reply, why = hub_claude.ask("x", {"ANTHROPIC_API_KEY": "k"}, runner=str(tmp_path / "none"),
                                usage_path=str(tmp_path / "u.json"), log=lambda *a: None)
    assert reply is None and "didn't answer" in why


def test_api_leaves_room_to_think_and_counts_todays_price(monkeypatch):
    """Sonnet always thinks first and that counts as output: a 600 limit could leave no words at all."""
    sent = {}

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "Yes, sir."}],
                               "usage": {"input_tokens": 1000000, "output_tokens": 100000}}).encode()

    def urlopen(req, timeout):
        sent.update(json.loads(req.data.decode()))
        return Reply()
    monkeypatch.setattr(hub_claude.urllib.request, "urlopen", urlopen)
    assert hub_claude._api("hi", {"ANTHROPIC_API_KEY": "k"}, 5) == ("Yes, sir.", 3.0)
    assert sent["max_tokens"] >= 2000 and sent["output_config"] == {"effort": "low"}
