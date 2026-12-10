"""Self-upgrade (Dec 8): signals, council picks, Claude Code on a branch, gates, PR, undo; hub fallback."""
import json
import os
import sys
import time

import pytest

import config
import skills
import upgrade_core as core
from skills import self_upgrade as su

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hub"))
import hub_upgrade  # noqa: E402


# ---------- the gate ----------

def test_guard_blocks_protected_secrets_and_test_tricks():
    assert core.guard([], "") == "nothing changed"
    assert "config.py" in core.guard([("M", "config.py")], "+x = 1")
    assert "brain/safety.py" in core.guard([("M", "brain/safety.py")], "")
    assert "only a person" in core.guard([("M", "skills/self_upgrade.py")], "")
    assert "only a person" in core.guard([("A", ".github/workflows/x.yml")], "")
    assert "test file" in core.guard([("D", "tests/test_x.py")], "")
    assert "key" in core.guard([("M", "skills/x.py")], "+GROQ = 'gsk_" + "a" * 30 + "'")
    assert "key" in core.guard([("M", "skills/x.py")], "+MY_API_KEY = \"abcdefghijklmnop\"")
    assert "removed 1 test" in core.guard([("M", "tests/test_x.py")], "-def test_a():\n-    pass")
    assert "skipped" in core.guard([("M", "tests/test_x.py")], "+@pytest.mark.skip\n+def test_b(): pass")
    assert "too big" in core.guard([("M", "skills/x.py")], "\n".join("+x" for _ in range(core.MAX_LINES + 1)))
    assert core.guard([("M", "skills/weather.py"), ("A", "tests/test_w.py")],
                      "+def faster():\n+def test_faster():\n-old") == ""


# ---------- signals ----------

def test_signals_find_what_went_wrong():
    t = time.time()
    entries = [{"t": t + i * 60, "q": "what's the weather", "ms": 12000, "st": {"reply": 9000}} for i in range(5)]
    entries.append({"t": t + 400, "q": "that's not what I asked", "ms": 3000})
    entries.append({"t": t + 500, "q": "no, I said the timer", "ms": 3000})
    lines = (["[groq] couldn't reach groq 429"] * 12 + ["[heard sound but couldn't make out words]"] * 6
             + ["[offline] needs the internet, answered at once: hi"] * 3)
    kinds = {c["kind"]: c for c in core.signals(entries, lines)}
    assert set(kinds) == {"slow", "repeat", "correct", "errors", "wake", "offline"}
    assert kinds["slow"]["weight"] == 2 and kinds["errors"]["weight"] == 2
    assert core.score(list(kinds.values())) >= 8
    assert core.signals([], []) == []


def test_details_of_what_he_asked():
    assert core.details("upgrade yourself to answer the weather faster") == "answer the weather faster"
    assert core.details("Hikari, upgrade yourself please") == ""


def test_council_picks_by_number():
    cands = [{"kind": "x", "title": "A", "evidence": "a", "weight": 2}, {"kind": "y", "title": "B", "evidence": "b",
             "weight": 1}, {"kind": "z", "title": "C", "evidence": "c", "weight": 1}]
    asked = []

    def convene(q, members, context=""):
        asked.append(q)
        return {"verdict": "Do upgrades 3 and 2.", "votes": {"3, 2": 2}}
    picks, r = core.decide(cands, 2, [{"name": "m"}], convene=convene)
    assert [p["title"] for p in picks] == ["C", "B"] and "PICK" in asked[0]
    picks, r = core.decide(cands, 2, [], convene=convene)   # no council: by weight
    assert picks[0]["title"] == "A" and r is None


# ---------- routing ----------

@pytest.mark.parametrize("text,tool", [("upgrade yourself", "upgrade_yourself"),
                                       ("Hikari, improve yourself", "upgrade_yourself"),
                                       ("undo the last upgrade", "undo_last_upgrade"),
                                       ("how did the upgrade go?", "upgrade_status")])
def test_route(text, tool):
    plan = skills.route(text)
    assert plan["direct"][0][0] == tool and "update_hikari" in plan["exclude"]


def test_update_yourself_is_not_an_upgrade():
    assert not any(n in ("upgrade_yourself",) for n, _ in skills.route("update yourself")["direct"])
    import nano_hub
    assert nano_hub.UPDATE_ASK.search("update yourself") and not nano_hub.UPDATE_ASK.search("upgrade yourself")


# ---------- one upgrade on the PC ----------

class FakeShell:
    def __init__(self, claude="Made answers faster.", names="M\tskills/weather.py\nA\ttests/test_w.py",
                 patch="+def test_w():\n+x", after_fail=""):
        self.calls, self.claude, self.names, self.patch, self.after_fail = [], claude, names, patch, after_fail
        self.tests = 0

    def __call__(self, cmd, cwd=None, timeout=600, env=None):
        self.calls.append(cmd)
        s = " ".join(cmd)
        if cmd[0].endswith("claude"):
            assert env is not None and "ANTHROPIC_API_KEY" not in env
            return 0, json.dumps({"result": self.claude}), ""
        if cmd[1:3] == ["-m", "pytest"]:
            self.tests += 1
            out = "FAILED tests/test_old.py::test_x\n"
            if self.tests > 1 and self.after_fail:
                out += "FAILED " + self.after_fail + "\n"
            return 1, out, ""
        if "--name-status" in cmd:
            return 0, self.names, ""
        if cmd[:3] == ["git", "diff", "--cached"]:
            return 0, self.patch, ""
        if cmd[0].endswith("gh") and "create" in cmd:
            return 0, "https://github.com/yadgv/Jarvis/pull/301\n", ""
        return 0, "", ""


@pytest.fixture
def pc(monkeypatch):
    monkeypatch.setattr(su.shutil, "which", lambda n: "/usr/bin/" + n)
    told = []
    monkeypatch.setattr(su, "tell", told.append)
    return told


def test_upgrade_opens_a_pr_when_gates_pass(pc, monkeypatch):
    sh = FakeShell()
    monkeypatch.setattr(su, "_sh", sh)
    res = su.upgrade_one({"title": "Answer faster", "evidence": "slow"}, {})
    assert res["status"] == "pr" and res["pr"] == 301, res["why"]
    flat = [" ".join(c) for c in sh.calls]
    assert any("worktree add -b hikari/upgrade-" in c for c in flat)
    assert any("push -u origin hikari/upgrade-" in c for c in flat)
    assert any("merge 301 --auto --squash" in c for c in flat)
    claude = next(c for c in sh.calls if c[0].endswith("claude"))
    assert "Edit(./config.py)" in claude[claude.index("--disallowedTools") + 1]
    assert su.history()[-1]["pr"] == 301


def test_blocked_diff_and_new_failures_never_push(pc, monkeypatch):
    sh = FakeShell(names="M\tconfig.py")
    monkeypatch.setattr(su, "_sh", sh)
    res = su.upgrade_one({"title": "x", "evidence": "y"}, {})
    assert res["status"] == "blocked" and not any("push" in c for c in sh.calls)
    sh = FakeShell(after_fail="tests/test_w.py::test_w")
    monkeypatch.setattr(su, "_sh", sh)
    res = su.upgrade_one({"title": "x", "evidence": "y"}, {})
    assert res["status"] == "failed" and "test_w" in res["why"] and not any("push" in c for c in sh.calls)
    sh = FakeShell(claude="NO CHANGE: already fine")
    monkeypatch.setattr(su, "_sh", sh)
    assert su.upgrade_one({"title": "x", "evidence": "y"}, {})["status"] == "no change"


def test_auto_runs_silently_once_a_day(pc, monkeypatch):
    bad = [{"kind": "errors", "title": "Fix errors", "evidence": "e", "weight": 2},
           {"kind": "slow", "title": "Faster", "evidence": "s", "weight": 2}]
    monkeypatch.setattr(su, "signals", lambda days=3, now=None: bad)
    ran = []
    monkeypatch.setattr(su, "plan_and_run", lambda trigger, asked="", found=None: ran.append((trigger, found)))
    su.check(now=1_000_000)
    assert ran == [("auto", bad)]
    su.check(now=1_000_000 + 3600)          # within SELF_UPGRADE_AUTO_HOURS: nothing
    assert len(ran) == 1
    monkeypatch.setattr(su, "signals", lambda days=3, now=None: bad[:1])   # not bad enough
    su.check(now=1_000_000 + 25 * 3600)
    assert len(ran) == 1


def test_daily_cap_and_needs_claude(pc, monkeypatch):
    monkeypatch.setattr(su, "_runs_today", lambda: config.SELF_UPGRADE_DAILY_RUNS)
    assert "enough for today" in su.upgrade_yourself({"details": "upgrade yourself"})
    monkeypatch.setattr(su.shutil, "which", lambda n: None)
    assert "isn't installed" in su.upgrade_yourself({})


def test_undo_closes_an_open_pr(pc, monkeypatch):
    calls = []

    def sh(cmd, cwd=None, timeout=600, env=None):
        calls.append(cmd)
        if "list" in cmd and "head:hikari/upgrade- sort:created-desc" in cmd:
            return 0, json.dumps([{"number": 300, "title": "Self-upgrade: Faster"}]), ""
        if "list" in cmd:
            return 0, "[]", ""
        if "view" in cmd:
            return 0, json.dumps({"state": "OPEN"}), ""
        return 0, "", ""
    monkeypatch.setattr(su, "_sh", sh)
    out = su.undo_last_upgrade({})
    assert "closed upgrade PR 300" in out and any("close" in c for c in calls)


# ---------- the hub ----------

class Log:
    def __init__(self):
        self.items = []

    def add(self, kind, text, important=False, failed=False):
        self.items.append((kind, text))


def make_hub(tmp_path, pc_on=False, keys=None):
    asked, pinged = [], []
    up = {"on": pc_on}
    h = hub_upgrade.HubUpgrader(str(tmp_path), Log(), lambda: keys or {}, pinged.append, lambda: up["on"],
                                lambda t: asked.append(t) or "PC: on it", log=lambda *a: None)
    return h, asked, pinged, up


def test_hub_hands_it_to_the_pc_or_queues(tmp_path):
    h, asked, _, up = make_hub(tmp_path, pc_on=True)
    assert h.answer("upgrade yourself") == "PC: on it" and asked == ["upgrade yourself"]
    assert h.answer("what's the time") is None
    up["on"] = False
    assert "PC is off" in h.answer("upgrade yourself") and h.queued()
    up["on"] = True
    assert h.tick() == "pc" and not h.queued()


def test_hub_does_it_itself_after_the_wait(tmp_path, monkeypatch):
    h, _, pinged, _ = make_hub(tmp_path)
    h.answer("upgrade yourself")
    assert h.tick(now=time.time() + 60) is None
    started = []
    monkeypatch.setattr(h, "run", lambda text: started.append(text))
    assert h.tick(now=time.time() + hub_upgrade.WAIT_H * 3600 + 60) == "hub"
    time.sleep(0.05)
    assert started == ["upgrade yourself"]


def test_hub_run_needs_claude_and_a_token(tmp_path):
    h, _, pinged, _ = make_hub(tmp_path)
    assert h.run("upgrade yourself") == [] and "HUB_GITHUB_TOKEN" in pinged[0]


def test_hub_merges_when_ci_is_green(tmp_path):
    class Http:
        def __init__(self):
            self.calls = []

        def request(self, method, url, **kw):
            self.calls.append((method, url))
            body = {"check_runs": [{"status": "completed", "conclusion": "success"}]} if "check-runs" in url else {}

            class R:
                status_code = 200

                def json(self):
                    return body
            return R()
    h, _, pinged, _ = make_hub(tmp_path, keys={"HUB_GITHUB_TOKEN": "t"})
    h.http = Http()
    assert h.merge_when_green("yadgv", "Jarvis", 5, "abc", sleep=lambda s: None)
    assert ("PUT", "https://api.github.com/repos/yadgv/Jarvis/pulls/5/merge") in h.http.calls
    assert "merged" in pinged[-1]


def test_pc_news_reaches_the_hub_activity_log():
    import nano_hub
    pc = nano_hub.PC({"token": "tok"})
    got = []
    pc.on_news = got.append
    assert pc.heard_from("tok", "", news=["Upgrades finished, sir."])
    assert got == ["Upgrades finished, sir."]


def test_room_hub_sends_news_with_the_heartbeat(monkeypatch):
    import room_hub
    sent = []

    class R:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(room_hub, "_load", lambda: {"token": "t"})
    monkeypatch.setattr(room_hub, "hub_address", lambda: "10.0.0.2")
    monkeypatch.setattr(room_hub.urllib.request, "urlopen",
                        lambda req, timeout=3: sent.append(json.loads(req.data)) or R())
    room_hub.push_news("PR 301 is up")
    assert room_hub.heartbeat_once()
    assert sent[0]["news"] == ["PR 301 is up"]
    assert room_hub.heartbeat_once() and "news" not in sent[1]


def test_short_upgrade_ask_skips_local_model_and_cache(monkeypatch):
    """Dec 9 bug: 'upgrade yourself' is short, so the local model answered ("can't tweak the code from here")."""
    from brain import cache, llm, local_llm, network
    monkeypatch.setattr(network, "online", lambda: True)
    monkeypatch.setattr(local_llm, "should_use", lambda *a, **k: True)
    monkeypatch.setattr(cache, "get_answer", lambda t: "I can't tweak my code from here, sir.")

    def no_local(*a, **k):
        raise AssertionError("local model must not answer this")
        yield
    monkeypatch.setattr(llm, "_local_turn", no_local)
    ran = []
    monkeypatch.setattr(skills, "run", lambda name, args: ran.append(name) or su.DONE + " On it, sir.")
    monkeypatch.setattr(llm.auto_memory, "run_in_background", lambda *a: None)
    monkeypatch.setattr(llm.memory, "save_history", lambda h: None)
    out = list(llm.think_stream("upgrade yourself"))
    assert ran == ["upgrade_yourself"] and out == ["On it, sir."]


def test_tests_never_open_tabs_or_windows():
    """Dec 9: the gate runs this suite on his PC; opening tabs/files/Explorer must be stubbed for every test."""
    import subprocess
    import webbrowser
    assert webbrowser.open("https://example.com") is True and webbrowser.open_new_tab("https://example.com")
    assert os.startfile("C:/x.txt") is None
    p = subprocess.Popen(["explorer", "/select,", "C:/x.txt"])
    assert p.wait() == 0


def test_cancel_stops_claude_and_pushes_nothing(pc, monkeypatch):
    """Dec 9: 'No.' right after the start got 'Cancelled' from the model, but the PR went up anyway."""
    sh = FakeShell()
    monkeypatch.setattr(su, "_sh", sh)

    def claude(task, folder):
        su._cancel.set()          # he says stop while Claude Code works
        return False, "cancelled"
    monkeypatch.setattr(su, "_claude", claude)
    results = su.run([{"title": "A", "evidence": "a"}, {"title": "B", "evidence": "b"}], "asked")
    assert [r["status"] for r in results] == ["cancelled", "cancelled"]
    assert not any("push" in c for c in sh.calls) and any("branch" in c and "-D" in c for c in sh.calls)
    assert "stopped" in pc[-1] and not su._cancel.is_set()


def test_bare_no_cancels_only_while_running(monkeypatch):
    assert not su.cancel_wanted("No.")
    assert su.cancel_wanted("stop the upgrade")
    assert su._run_lock.acquire(blocking=False)
    try:
        monkeypatch.setattr(su, "_run_at", time.time())
        assert su.cancel_wanted("No.") and su.cancel_wanted("Hikari, stop")
        assert not su.cancel_wanted("no, play some music")
        plan = skills.route("No.")
        assert plan["direct"] == [("cancel_upgrade", {})]
        assert "Stopping" in su.cancel_upgrade({}) and su._cancel.is_set()
    finally:
        su._cancel.clear()
        su._run_lock.release()
    assert "no upgrade running" in su.cancel_upgrade({})


def test_sh_kills_a_running_command_on_cancel():
    import threading
    threading.Timer(0.5, su._cancel.set).start()
    t0 = time.time()
    try:
        code, _, err = su._sh([sys.executable, "-c", "import time; time.sleep(30)"], timeout=60)
    finally:
        su._cancel.clear()
    assert code == 130 and err == "cancelled" and time.time() - t0 < 10
