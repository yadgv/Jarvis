"""Claude Code by voice: read back first, start only after a yes, report when done."""
import json
import subprocess
import threading

import skills
import telegram_bot
from skills import claude_code, timers


def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(claude_code, "PROJECTS", {"jarvis": str(tmp_path)})
    monkeypatch.setattr(claude_code.shutil, "which", lambda n: "/usr/bin/claude")
    monkeypatch.setattr(claude_code, "_draft", None)
    monkeypatch.setattr(claude_code, "_running", {})


def test_needs_a_yes_in_a_later_turn(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path)
    assert "Ready" in claude_code.plan_task({"project": "Jarvis", "task": "Fix the timer bug."})
    assert "Wait for him" in claude_code.start_task({})
    monkeypatch.setattr(skills, "turn", skills.turn + 1)

    done = threading.Event()
    said = []
    monkeypatch.setattr(timers, "announce", lambda t: (said.append(t), done.set()))
    monkeypatch.setattr(telegram_bot, "notify", lambda t: True)
    calls = []

    def fake_run(cmd, cwd, **k):
        calls.append((cmd, cwd))
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"result": "Fixed it. Tests pass. Details."}), "")
    monkeypatch.setattr(claude_code.subprocess, "run", fake_run)
    assert "Started" in claude_code.start_task({})
    assert done.wait(5)
    assert calls[0][1] == str(tmp_path) and "-p" in calls[0][0]
    assert "finished on jarvis" in said[0] and "Fixed it" in said[0] and "phone" in said[0]


def test_unknown_project_and_missing_cli(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path)
    monkeypatch.setattr(claude_code, "PROJECTS", {"a": str(tmp_path), "b": str(tmp_path)})
    assert "Which project" in claude_code.plan_task({"project": "zzz", "task": "x"})
    monkeypatch.setattr(claude_code.shutil, "which", lambda n: None)
    assert "isn't installed" in claude_code.plan_task({"project": "a", "task": "x"})


def test_builds_a_new_app_and_opens_it(monkeypatch, tmp_path, private_files):
    setup(monkeypatch, tmp_path)
    apps_file = tmp_path / "apps.json"
    monkeypatch.setattr(claude_code, "_apps_path", lambda: str(apps_file))
    out = claude_code.plan_app({"what": "a pomodoro timer", "name": "pomodoro"})
    assert "Ready to have Claude Code build \"pomodoro\"" in out and "after he says yes" in out
    assert "Wait for him" in claude_code.start_task({})
    monkeypatch.setattr(skills, "turn", skills.turn + 1)
    done, said, calls, opened = threading.Event(), [], [], []
    monkeypatch.setattr(timers, "announce", lambda t: (said.append(t), done.set()))
    monkeypatch.setattr(telegram_bot, "notify", lambda t: False)

    def fake_run(cmd, cwd, **k):
        calls.append((cmd, cwd))
        with open(f"{cwd}/index.html", "w") as f:
            f.write("<h1>Pomodoro</h1>")
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"result": "Built a pomodoro timer. Open index.html."}), "")
    monkeypatch.setattr(claude_code.subprocess, "run", fake_run)
    monkeypatch.setattr(claude_code, "_open_app", lambda folder: opened.append(folder) or "index.html")
    assert "Started" in claude_code.start_task({})
    assert done.wait(5)
    cmd, cwd = calls[0]
    folder = str(private_files / "Documents" / "Jarvis apps" / "pomodoro")
    assert cwd == folder and opened == [folder]
    task = cmd[cmd.index("-p") + 1]
    assert "pomodoro timer" in task and "single index.html" in task and "outside this folder" in task
    assert "opened it" in said[0]
    # It's a project now, so he can ask for changes, even after a restart.
    assert claude_code.PROJECTS["pomodoro"] == folder
    assert json.loads(apps_file.read_text()) == {"pomodoro": folder}
    monkeypatch.setattr(claude_code, "PROJECTS", {})
    claude_code._load_apps()
    assert claude_code.PROJECTS == {"pomodoro": folder}
    assert "already an app called pomodoro" in claude_code.plan_app({"what": "another", "name": "Pomodoro"})


def test_app_without_claude_code_says_how_to_install(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path)
    monkeypatch.setattr(claude_code.shutil, "which", lambda n: None)
    out = claude_code.plan_app({"what": "a game"})
    assert "install.ps1" in out and "sign in" in out


def test_app_requests_get_the_app_tools_and_yes_starts_it():
    for ask in ("build me a pomodoro timer app", "make me a little web page for my schedule",
                "add a dark mode to my pomodoro app", "code a simple snake game"):
        assert "plan_new_app" in skills.pick_tools(ask), ask
    assert skills.FOLLOW_UPS["plan_new_app"] == ("start_claude_code_task",)


def think_setup(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path)
    from brain import paid
    import config
    monkeypatch.setattr(claude_code, "_think", None)
    monkeypatch.setattr(paid, "ask_first", lambda: True)
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    calls = []

    def fake_run(cmd, cwd, env=None, **k):
        calls.append((cmd, env))
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"result": "Python first, sir."}), "")

    monkeypatch.setattr(claude_code.subprocess, "run", fake_run)
    return calls


def test_think_hard_asks_first_then_uses_subscription(monkeypatch, tmp_path):
    calls = think_setup(monkeypatch, tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-paid")
    assert "Not sent yet" in claude_code.think_hard({"question": "Why 42?"})
    assert "already asked" in claude_code.think_hard({"question": "Why 42, in depth?"})   # same turn: no loop
    assert not calls
    monkeypatch.setattr(skills, "turn", skills.turn + 1)
    out = claude_code.think_hard({"confirmed": True})
    assert out == claude_code.THINK_DONE + " Python first, sir."
    cmd, env = calls[0]
    assert cmd[1] == "-p" and "Why 42?" in cmd[2]
    assert "ANTHROPIC_API_KEY" not in env       # his plan, not the paid API key
    assert not claude_code.think_waiting()


def test_hub_transcript_yes_runs_the_question_he_was_asked(monkeypatch, tmp_path):
    """Dec 2 log: after "Yes, please." / "go ahead" Groq kept rewriting the question and
    think_hard kept saying 'Not sent yet', so Claude was never called."""
    calls = think_setup(monkeypatch, tmp_path)
    said = "Think hard about whether I should learn Python or JavaScript first for building robots."
    plan = skills.route(said)
    assert plan["direct"] == [("think_hard", {"question": said})] and "think_hard" in plan["exclude"]
    assert "Not sent yet" in skills.run(*plan["direct"][0])
    claude_code._think = None          # PC Hikari restarted for an update in between: still waiting
    monkeypatch.setattr(skills, "turn", skills.turn + 1)
    for yes in ("Yes, please.", "go ahead"):
        plan = skills.route(yes)
        assert "think_hard" in plan["exclude"]         # the model can't call (and loop on) it
        if ("think_hard", {"confirmed": True}) in plan["direct"]:
            break
    out = skills.run("think_hard", {"confirmed": True})
    assert out.endswith("Python first, sir.")
    assert said in calls[0][0][2]       # the question he was asked about, not a rewrite
    assert not any(n == "think_hard" for n, _ in skills.route("go ahead")["direct"])   # nothing waiting now


def test_no_drops_the_waiting_question(monkeypatch, tmp_path):
    think_setup(monkeypatch, tmp_path)
    claude_code.think_hard({"question": "Why 42?"})
    assert claude_code.think_waiting()
    assert not skills.route("no thanks")["direct"]
    assert not claude_code.think_waiting()


def test_think_hard_tool_is_picked():
    assert "think_hard" in skills.pick_tools("think hard about this proof")
    assert "think_hard" not in skills.FOLLOW_UPS


def test_hub_says_pc_is_off_when_asked_to_think_hard():
    import importlib, sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hub"))
    nano_hub = importlib.import_module("nano_hub")
    assert nano_hub.THINK_HARD.search("hikari think hard about my essay")


def test_think_hard_is_routed_not_left_to_the_model(monkeypatch, tmp_path):
    think_setup(monkeypatch, tmp_path)
    for words in ("hikari can you ask claude which is better", "think really hard: is P = NP"):
        assert any(n == "think_hard" for n, _ in skills.route(words)["direct"])
    assert not any(n == "think_hard" for n, _ in skills.route("yes")["direct"])   # nothing waiting


def test_hub_transcript_yes_starts_the_app_not_an_old_question(monkeypatch, tmp_path, private_files):
    """Dec 2 hub log: a cut-off "ask Claude to make me a" was sent to think_hard, then his yes to
    the notes app ran that stale question (reply-only) instead of starting Claude Code."""
    think_setup(monkeypatch, tmp_path)
    setup(monkeypatch, tmp_path)
    plan = skills.route("Can you ask Claude to make me a")
    assert not plan["direct"] and "think_hard" in plan["exclude"] and "plan_new_app" in plan["exclude"]
    assert "cut off" in plan["note"]
    assert not claude_code.think_waiting()

    plan = skills.route("Ask Claude to create a Notes app.")
    assert not plan["direct"] and "think_hard" in plan["exclude"]     # the model picks plan_new_app
    assert "build" in claude_code.think_hard({"question": "Ask Claude to create a Notes app."})
    claude_code._set_pending("an old question")                       # even if one was waiting...
    assert "Ready" in claude_code.plan_app({"what": "a notes app", "name": "notes"})
    assert not claude_code.think_waiting()                            # ...the app build replaced it
    assert not claude_code.draft_waiting()                            # same turn: no yes yet
    monkeypatch.setattr(skills, "turn", skills.turn + 1)
    plan = skills.route("Yes.")
    assert plan["direct"] == [("start_claude_code_task", {})] and "think_hard" in plan["exclude"]


def test_new_request_drops_a_waiting_think_question(monkeypatch, tmp_path):
    think_setup(monkeypatch, tmp_path)
    claude_code.think_hard({"question": "Why 42?"})
    monkeypatch.setattr(skills, "turn", skills.turn + 1)
    assert not skills.route("what's the weather tomorrow")["direct"]
    assert not claude_code.think_waiting()
    assert not any(n == "think_hard" for n, _ in skills.route("yes")["direct"])


def test_no_drops_a_waiting_app_build(monkeypatch, tmp_path, private_files):
    setup(monkeypatch, tmp_path)
    claude_code.plan_app({"what": "a timer", "name": "timer"})
    monkeypatch.setattr(skills, "turn", skills.turn + 1)
    assert claude_code.draft_waiting()
    assert not skills.route("no thanks")["direct"]
    assert not claude_code.draft_waiting()
