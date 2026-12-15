"""Wave two: situation line, live-fact search first, multi-step requests, steady brains first."""
from datetime import datetime, timedelta

import config
from brain import fresh, planner, providers, situation
from test_cheapest_brain import brain, calls_tool, says  # noqa: F401 (fixture)


def test_planner_splits_jobs_but_not_names():
    assert planner.steps("turn off the lights, set a 10 minute timer and then play lofi") == [
        "turn off the lights", "set a 10 minute timer", "play lofi"]
    assert planner.steps("open chrome and search for cats") == ["open chrome", "search for cats"]
    assert planner.steps("play rock and roll") == []
    assert planner.steps("remind me to call mom and buy milk") == []
    assert "2 things" in planner.note(["open chrome", "search for cats"])


def test_fresh_only_for_live_world_facts():
    assert fresh.needs_search("who won the leafs game last night?")
    assert fresh.needs_search("how much does a ps5 cost right now?")
    assert fresh.needs_search("who is the current prime minister of canada")
    for t in ("what is the capital of france", "what's my next class today?", "what's the weather today?",
              "what's the latest news?", "who are you", "how much is this right now?"):
        assert not fresh.needs_search(t), t
    assert fresh.query("Hikari, tell me who won the game yesterday?") == "who won the game yesterday"


def test_next_event_phrase():
    now = datetime(2026, 12, 15, 15, 0).astimezone()
    ev = [(now + timedelta(hours=2, minutes=30), False, now + timedelta(hours=4), "Gym", "GoodLife\nOshawa"),
          (now - timedelta(hours=1), False, now - timedelta(minutes=5), "Done", ""),
          (now, True, now + timedelta(days=1), "All day thing", "")]
    assert situation.next_event(ev, now) == "next event: Gym at 5:30 PM (in 2 h 30 min) at GoodLife"
    ev.append((now - timedelta(minutes=10), False, now + timedelta(minutes=50), "Math", ""))
    assert situation.next_event(ev, now) == "now: Math until 3:50 PM"


def test_situation_line_uses_cache_and_never_blocks(monkeypatch):
    monkeypatch.setattr(config, "SITUATION_CONTEXT", True)
    monkeypatch.setattr(situation, "_cache", {"cal": (1e18, "next event: Gym at 5:30 PM"),
                                              "weather": (1e18, "weather now: -3°C")})
    monkeypatch.setattr(situation.time, "monotonic", lambda: 1e18)
    line = situation.prompt_line()
    assert "Gym at 5:30 PM" in line and "-3°C" in line and "never recite" in line
    monkeypatch.setattr(config, "SITUATION_CONTEXT", False)
    assert situation.prompt_line() == ""


def test_flaky_brain_moves_behind_steady_one(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "gsk")
    monkeypatch.setattr(config, "GROQ_MODELS", ["a", "b"])
    monkeypatch.setattr(providers, "_resting", {})
    assert [t["model"] for t in providers.groq_targets()] == ["a", "b"]
    providers.record("a", False)
    assert [t["model"] for t in providers.groq_targets()] == ["a", "b"]   # one slip is ignored
    providers.record("a", False)
    assert [t["model"] for t in providers.groq_targets()] == ["b", "a"]
    providers.record("b", True, 20.0)   # slow, but only half a strike
    assert [t["model"] for t in providers.groq_targets()] == ["b", "a"]


def test_live_question_searches_first(brain, monkeypatch):
    ran = []
    monkeypatch.setattr(brain.llm.skills, "run", lambda n, a: ran.append((n, a)) or "Leafs 4, Habs 2 (Dec 14).")
    brain.replies.append(says("The Leafs won four to two last night."))
    assert list(brain.llm.think_stream("who won the leafs game last night?")) == ["The Leafs won four to two last night."]
    assert ran == [("web_search", {"query": "who won the leafs game last night"})]
    assert "not from memory" in brain.sent[0][1]["messages"][-1]["content"]


def test_several_jobs_get_listed_and_more_rounds(brain, monkeypatch):
    ran = []
    monkeypatch.setattr(brain.llm.skills, "run", lambda n, a: ran.append(n) or "ok")
    brain.replies += [calls_tool("set_timer", {"minutes": 10}), calls_tool("play_music", {"query": "lofi"}),
                      says("Timer set and lofi is playing now.")]
    out = list(brain.llm.think_stream("set a 10 minute timer and then play lofi"))
    assert out == ["Timer set and lofi is playing now."] and ran == ["set_timer", "play_music"]
    assert any("2 things" in str(m.get("content")) for m in brain.sent[0][1]["messages"] if m["role"] == "user")
    assert brain.llm._extra_rounds == planner.EXTRA_ROUNDS


def test_week_plan_runs_weekly_review_directly():
    import skills
    plan = skills.route("plan my week")
    assert ("weekly_review", {}) in plan["direct"]
    assert not any(n == "weekly_review" for n, _ in skills.route("brief me")["direct"])


def test_weekly_review_gathers_the_week(monkeypatch):
    from skills import calendar_events, goals, weather, weekly_review
    seen = {}
    monkeypatch.setattr(calendar_events, "get_events", lambda a: seen.setdefault("cal", a) and "Mon: Gym")
    monkeypatch.setattr(goals, "list_goals", lambda a=None: "- Learn Python: 1/4 steps done")
    monkeypatch.setattr(weather, "get_weather", lambda a: "Snow Tuesday")
    out = weekly_review.weekly_review()
    assert seen["cal"] == {"day": "today", "days": 7}
    assert "Mon: Gym" in out and "Learn Python" in out and "suggestions" in out


def test_pc_sends_lessons_and_hub_uses_them(monkeypatch):
    import json
    import os
    import room_hub
    with open(os.path.join(config.MEMORY_DIR, "lessons.json"), "w") as f:
        json.dump([{"lesson": "When he says play music he means Apple Music", "t": 1}], f)
    assert room_hub.lessons() == ["When he says play music he means Apple Music"]
    from test_smarter_hikari import _load
    nano = _load("nano_hub", ("hub", "nano_hub.py"))
    sent = {}
    brain = nano.FreeBrain({"facts": [], "lessons": room_hub.lessons()})
    monkeypatch.setattr(brain, "keys", lambda: {})
    monkeypatch.setattr(nano.free_brains, "first_reply",
                        lambda messages, *a, **k: (sent.setdefault("sys", messages[0]["content"]) and "Okay.", "m"))
    brain.think("play some music")
    assert "Apple Music" in sent["sys"]
