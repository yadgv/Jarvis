"""Weekly self-suggestions: note format, dedupe, phone replies, schedule, free models only."""
from datetime import datetime

import pytest

from skills import self_suggest as ss


@pytest.fixture
def note(tmp_path, monkeypatch):
    monkeypatch.setattr(ss, "evidence", lambda now=None, get=None: {"usage": ["asked 3x: play rain sounds"],
                                                                    "issues": [], "repos": []})
    monkeypatch.setattr(ss, "known_skills", lambda: ["Weather: forecast for his city"])
    monkeypatch.setattr(ss, "decisions", lambda: ["Whiteboard animations dropped; don't revisit"])
    return str(tmp_path / "Suggestions.md")


def fake_model(answer):
    seen = {}

    def complete(system, user, max_tokens):
        seen["user"] = user
        return answer
    return complete, seen


def test_run_saves_rows_and_sends_top_three(note):
    complete, seen = fake_model("Rain sounds | asked 3x this week | S\nA | b | M\n"
                                "Sleep timer for music | c | S\nPackage tracker | d | L\n"
                                "Whiteboard animations | e | M\nForecast weather for city | f | S")
    sent = []
    new = ss.run(datetime(2026, 12, 6, 20), complete=complete, notify=sent.append, path=note)
    # a skill he has ("weather ... city"), a dropped idea and a blank title are skipped
    assert [r["idea"] for r in new] == ["Rain sounds", "Sleep timer for music", "Package tracker"]
    assert "Whiteboard animations dropped" in seen["user"]
    rows = ss.read_rows(note)
    assert [r["id"] for r in rows] == list(range(1, len(new) + 1)) and rows[0]["status"] == "new"
    assert len(sent) == 1 and "#1 Rain sounds" in sent[0] and "#3 Package tracker" in sent[0]


def test_past_suggestions_are_not_repeated_and_ids_continue(note):
    sent = []
    ss.run(datetime(2026, 12, 6, 20), complete=fake_model("Rain sounds | x | S")[0], notify=sent.append, path=note)
    new = ss.run(datetime(2026, 12, 13, 20), complete=fake_model("Rain sounds player | x | S\nTide times | y | S")[0],
                 notify=sent.append, path=note)
    assert [(r["id"], r["idea"]) for r in new] == [(2, "Tide times")]


def test_no_ideas_means_no_message(note):
    sent = []
    assert ss.run(complete=fake_model("nothing useful")[0], notify=sent.append, path=note) == []
    assert sent == []


def test_phone_reply_sets_status(note):
    ss.write_rows([{"id": 1, "date": "2026-12-06", "idea": "Rain sounds", "why": "w", "effort": "S",
                    "status": "new"}], note)
    assert "Marked #1" in ss.handle_reply("Yes 1", note)
    assert ss.read_rows(note)[0]["status"] == "yes"
    assert "Dropped #1" in ss.handle_reply("no #1", note)
    assert "number 9" in ss.handle_reply("yes 9", note)
    assert ss.handle_reply("yes please play music", note) is None


def test_cells_with_pipes_stay_one_row(note):
    ss.write_rows([{"id": 1, "date": "d", "idea": "a | b", "why": "line\nbreak", "effort": "S", "status": "new"}],
                  note)
    assert ss.read_rows(note)[0]["idea"] == "a / b"


def test_schedule():
    sun8 = datetime(2026, 12, 6, 20, 30)
    assert ss.due(None, sun8) and not ss.due(None, datetime(2026, 12, 6, 10))
    assert not ss.due(sun8.timestamp() - 3600, sun8)
    assert ss.due(sun8.timestamp() - 7 * 86400, sun8)
    assert ss.due(datetime(2026, 12, 1).timestamp() - 9 * 86400, datetime(2026, 12, 1))  # missed week


def test_github_search_failure_is_quiet():
    def get(*a, **k):
        raise OSError("offline")
    assert ss.github_ideas(get) == []


def test_free_only_never_calls_claude(monkeypatch):
    from brain import llm, network, providers
    monkeypatch.setattr(network, "online", lambda: True)
    monkeypatch.setattr(providers, "order", lambda: ["claude"])
    monkeypatch.setattr(llm, "_use_claude", lambda: True)

    class Boom:
        class messages:
            @staticmethod
            def create(**k):
                raise AssertionError("Claude was called")
    monkeypatch.setattr(llm, "_client", Boom, raising=False)
    with pytest.raises(RuntimeError):
        llm.complete("s", "u", free_only=True)


def test_telegram_yes_reply_skips_the_brain(monkeypatch, note):
    import config
    import telegram_bot
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "1:a")
    monkeypatch.setattr(config, "TELEGRAM_ALLOWED_IDS", "42")
    monkeypatch.setattr(telegram_bot, "_call", lambda *a, **k: {})
    monkeypatch.setattr(telegram_bot, "_think", lambda t: pytest.fail("brain called"))
    monkeypatch.setattr(ss, "NOTE", note)
    ss.write_rows([{"id": 2, "date": "d", "idea": "Tides", "why": "w", "effort": "S", "status": "new"}], note)
    msg = {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "yes 2"}
    assert "Marked #2" in telegram_bot.handle({"message": msg})


def test_usage_takes_a_datetime(tmp_path, monkeypatch):
    from brain import usage as usage_log
    monkeypatch.setattr(usage_log, "requests_path", lambda: str(tmp_path / "r.jsonl"))
    assert ss.usage(datetime(2026, 12, 6, 20))[0] == "0 requests this week"


def test_feature_freeze_asks_for_fixes_only(note, monkeypatch):
    """C5 (Dec 3): during the freeze the prompt asks for fixes, and no GitHub feature ideas are fetched."""
    import config
    monkeypatch.setattr(config, "SELF_SUGGEST_FIXES_ONLY", True)
    prompts, sent = [], []
    ss.run(datetime(2026, 12, 6, 20), complete=lambda system, user, n: prompts.append(system) or "Restart dead microphone | x | S",
           notify=sent.append, path=note)
    assert "FIXES" in prompts[0] and "No new features" in prompts[0]
    assert sent[0].startswith("Fixes I could make")
    monkeypatch.undo()
    monkeypatch.setattr(config, "SELF_SUGGEST_FIXES_ONLY", True)
    called = []
    monkeypatch.setattr(ss, "usage", lambda now=None: [])
    monkeypatch.setattr(ss, "open_issues", lambda: [])
    monkeypatch.setattr(ss, "github_ideas", lambda get=None, now=None: called.append(1) or [])
    assert ss.evidence()["repos"] == [] and called == []
