"""Dec 3 hub log: "ask Claude to make me a calorie tracker" looped on "which project?", a yes ran
think_hard instead of a build, progress was made up, a 429 lost a reply, and the hub heard the
PC's own "I've updated myself" as his words."""
import time

import skills
from audio import echo
from brain import backup, llm, providers
from skills import claude_code


def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(claude_code, "PROJECTS", {"jarvis": str(tmp_path), "Notes": str(tmp_path)})
    monkeypatch.setattr(claude_code.shutil, "which", lambda n: "/usr/bin/claude")
    monkeypatch.setattr(claude_code, "_draft", None)
    monkeypatch.setattr(claude_code, "_running", {})
    monkeypatch.setattr(claude_code, "_last", None)


def test_a_new_project_name_makes_a_new_app_folder(monkeypatch, tmp_path, private_files):
    setup(monkeypatch, tmp_path)
    out = claude_code.plan_task({"project": "CalorieTracker", "task": "A calorie tracker with a daily log."})
    assert "Ready to have Claude Code build \"CalorieTracker\"" in out and "Jarvis apps" in out
    assert claude_code._draft[0] == "CalorieTracker" and claude_code._draft[6] is True   # a new folder
    monkeypatch.setattr(skills, "turn", skills.turn + 1)
    assert claude_code.draft_waiting()
    assert ("start_claude_code_task", {}) in skills.route("yes")["direct"]   # his yes builds it


def test_think_hard_wont_take_a_build(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path)
    monkeypatch.setattr(claude_code, "_set_pending", lambda q: None)
    out = claude_code.think_hard({"question": "Make a calorie counter project"})
    assert "plan_new_app" in out


def test_status_is_the_real_state(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path)
    assert "nothing was started" in claude_code.status({}) and "don't make up" in claude_code.status({})
    monkeypatch.setattr(claude_code, "_running", {"calorie": time.monotonic() - 120})
    assert "still working" in claude_code.status({})
    for asked in ("Can I get an update on the app?", "What's going on with that app that I told you to build?",
                  "is my calorie app done yet"):
        assert ("claude_code_status", {}) in skills.route(asked)["direct"], asked
    for other in ("update the app to dark mode", "what time is it", "ask Claude to make me a tracker app"):
        assert ("claude_code_status", {}) not in skills.route(other)["direct"], other


def test_rate_limit_after_speaking_goes_to_the_next_model(monkeypatch):
    monkeypatch.setattr(providers, "order", lambda: ["groq"])
    monkeypatch.setattr(providers, "free_targets", lambda n: [{"model": "big", "rest_key": "big"},
                                                              {"model": "small", "rest_key": "small"}])
    monkeypatch.setattr(providers, "_resting", {})
    asked = []

    def turn(user_text, system, said, tools_used, exclude, history, target):
        asked.append(user_text)
        if target["model"] == "big":
            said.append("Sure.")
            yield "Sure."
            raise backup.ProviderError("Groq big error 429: Rate limit reached", status=429)
        said.append("It's started.")
        yield "It's started."
    monkeypatch.setattr(llm, "_openai_turn", turn)
    said = []
    assert list(llm._chain("build it", "sys", said, [])) == ["Sure.", "It's started."]
    assert "already said" in asked[1] and "Sure." in asked[1]


def test_hub_ignores_the_pcs_own_voice():
    echo.said("I've updated myself to v2026.12.03-56.")
    assert echo.is_echo("I've updated myself to V")
    assert not echo.is_echo("Can you ask Claude to build me something?")
    assert not echo.is_echo("yes")
