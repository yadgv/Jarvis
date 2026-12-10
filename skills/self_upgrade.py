"""Hikari upgrades himself (Dec 8, ziad): "upgrade yourself", or on his own when he's been doing badly.

1. Candidates (no model, upgrade_core.signals): his requests (memory/requests.jsonl) and jarvis.log for
   the last days, plus open Known issues and `yes` Suggestions. "upgrade yourself to <x>" = just <x>.
2. The council (free models) picks up to SELF_UPGRADE_MAX.
3. Each pick goes to Claude Code on this PC (`claude -p`, his Claude plan, API key stripped) in its own git
   worktree on a new branch from origin/main. It may edit and run Python; it can't push, commit, use gh
   or the web.
4. Gates (upgrade_core.guard, outside anything Claude Code may edit): protected files, secrets, removed
   or skipped tests, size; then the whole test suite must have no new failures vs main.
5. Pass: commit, push, PR with gh, auto-merge once CI passes. Fail: branch dropped.
Every proposal, council vote and result goes to memory/upgrades.jsonl; results are spoken, sent to
Telegram and to the room hub's activity log ("update me"). "undo the last upgrade" closes the PR or
opens a revert. When the PC is off the hub does it (hub/hub_upgrade.py).

Consent (ziad, Dec 8): "upgrade yourself" runs at once; when he notices on his own (at most every
SELF_UPGRADE_AUTO_HOURS, things bad enough) he runs silently and then says what he did. Runs a day capped.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime

import config
from brain import memory

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import upgrade_core as core  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = "upgrades.jsonl"
STATE = "self_upgrade.json"     # {"auto_at": t, "runs": [t, ...]}
CHECK_EVERY = 3600
CLAUDE_TIMEOUT = 40 * 60
TEST_TIMEOUT = 20 * 60
MAX_TURNS = 60
DONE = "Self-upgrade:"          # a result starting with this is spoken as is
_TS = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)  ")
UPGRADE, UNDO, STATUS = core.UPGRADE, core.UNDO, core.STATUS

_run_lock = threading.Lock()
_state_lock = threading.Lock()
_started = False
_cancel = threading.Event()     # "stop the upgrade" / a bare "no" right after it started
_run_at = 0.0                   # when the running upgrade started
_run_prs = []                   # PRs this run opened (closed again if he cancels at the last second)
CANCEL = re.compile(r"\b(?:cancel|stop|abort|kill|halt|scrap|forget)\b.{0,20}\bupgrad", re.I)
BARE_NO = re.compile(r"^\W*(?:(?:hikari|nour)\W+)?(?:no|nope|nah|stop|cancel|don'?t|never ?mind|wait|"
                     r"forget it|not now|hold on)(?:\W+(?:that|it|this|please|sir|hikari|stop))*\W*$", re.I)
CANCEL_WINDOW = 10 * 60         # a bare "no" counts as cancel this long after the start


# ---------- small helpers (tests replace _sh) ----------

def _kill(proc):
    """Stop a process and its children (Claude Code starts its own)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=20)
        else:
            proc.kill()
    except Exception:
        pass


def _sh(cmd, cwd=None, timeout=600, env=None):
    """(returncode, stdout, stderr). Never raises. Stopped at once (130, "cancelled") when he cancels."""
    try:
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace", env=env)
    except Exception as e:
        return 127, "", "{}: {}".format(type(e).__name__, e)
    end = time.monotonic() + timeout
    while True:
        try:
            out, err = proc.communicate(timeout=1)
            return proc.returncode, out or "", err or ""
        except subprocess.TimeoutExpired:
            if _cancel.is_set():
                _kill(proc)
                proc.communicate()
                return 130, "", "cancelled"
            if time.monotonic() > end:
                _kill(proc)
                proc.communicate()
                return 124, "", "timed out after {} s".format(timeout)
        except Exception as e:
            _kill(proc)
            return 127, "", "{}: {}".format(type(e).__name__, e)


def _git(args, cwd=ROOT, timeout=300):
    return _sh(["git"] + list(args), cwd=cwd, timeout=timeout)


def _gh(args, cwd=ROOT, timeout=120):
    exe = shutil.which("gh")
    if not exe:
        return 127, "", "gh isn't installed"
    return _sh([exe] + list(args), cwd=cwd, timeout=timeout)


def _python():
    """The console python (pythonw.exe, used at login, prints nothing)."""
    exe = sys.executable or "python"
    head, tail = os.path.split(exe)
    if tail.lower() == "pythonw.exe":
        exe = os.path.join(head, "python.exe")
    return exe


def _now():
    return time.time()


def _state():
    s = memory._read(STATE, {})
    return s if isinstance(s, dict) else {}


def record(entry):
    """One line in memory/upgrades.jsonl (newest 300 kept)."""
    entry = dict(entry, t=round(_now(), 1))
    rows = history()[-299:] + [entry]
    _write_log(rows)
    return entry


def _write_log(rows):
    try:
        os.makedirs(config.MEMORY_DIR, exist_ok=True)
        with open(os.path.join(config.MEMORY_DIR, LOG), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    except OSError as e:
        print(f"[upgrade] couldn't write the log: {e}")


def history():
    try:
        with open(os.path.join(config.MEMORY_DIR, LOG), encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except (OSError, ValueError):
        return []


def tell(text):
    """Say it, send it to his phone, and to the room hub's activity log ("update me")."""
    print(f"[upgrade] {text}")
    try:
        from skills import timers
        timers.announce(text)
    except Exception as e:
        print(f"[upgrade] couldn't say it: {e}")
    try:
        import telegram_bot
        telegram_bot.notify("Hikari self-upgrade: " + text)
    except Exception as e:
        print(f"[upgrade] couldn't send to Telegram: {e}")
    try:
        import room_hub
        room_hub.push_news(text)
    except Exception:
        pass


# ---------- 1. candidates ----------

def _log_lines(days, now):
    """jarvis.log lines from the last `days` (reads the newest 3 MB)."""
    path = getattr(config, "LOG_FILE", None)
    if not path or not os.path.exists(path):
        return []
    since = datetime.fromtimestamp(now - days * 86400).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 3 * 1024 * 1024))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    out = []
    for line in text.splitlines():
        m = _TS.match(line)
        if m and m.group(1) >= since:
            out.append(line[m.end():])
    return out


def signals(days=3, now=None):
    import stats_log
    from brain import usage
    now = now or _now()
    return core.signals(stats_log.load(usage.requests_path(), days=days, now=now), _log_lines(days, now), days)


def candidates(days=7, now=None):
    """Signals first, then open Known issues, then `yes` Suggestions."""
    from skills import self_suggest
    out = signals(days, now)
    for issue in self_suggest.open_issues()[:3]:
        out.append({"kind": "issue", "title": issue[:80], "evidence": "open in the vault's Known issues: " + issue[:300],
                    "weight": 1})
    for r in self_suggest.read_rows():
        if r.get("status") == "yes":
            out.append({"kind": "idea", "title": r["idea"], "evidence": "he said yes to this idea: " + r["why"],
                        "weight": 1})
    return out


def decide(cands, convene=None, members=None):
    """The council (free models) picks up to SELF_UPGRADE_MAX. (picks, council result or None)."""
    import council
    if members is None:
        from skills import council as pc_council
        members = council.members_from_keys(pc_council._keys())
    return core.decide(cands, getattr(config, "SELF_UPGRADE_MAX", 2), members, convene=convene,
                       save=lambda r: council.save(os.path.join(config.MEMORY_DIR, "council.jsonl"), r))


# ---------- 2. Claude Code makes each one ----------

def failures(folder):
    """(ran, failed test ids, output tail) for the whole suite in folder."""
    code, out, err = _sh([_python(), "-m", "pytest", "-q", "-rfE", "-p", "no:cacheprovider"], cwd=folder,
                         timeout=TEST_TIMEOUT)
    failed = set(re.findall(r"^(?:FAILED|ERROR) (\S+)", out, re.M))
    return code in (0, 1), failed, (out + err)[-600:]


def _claude(task, folder):
    """Claude Code headless in folder: (ok, its one-sentence summary)."""
    exe = shutil.which("claude")
    if not exe:
        return False, "Claude Code isn't installed on the PC"
    from skills import claude_code
    allowed = ["Read", "Edit", "Write", "Glob", "Grep", "Bash(python *)", "Bash(python3 *)", "Bash(python3.13 *)",
               "Bash(py *)", "Bash(pytest *)", "Bash(git diff*)", "Bash(git status*)", "Bash(git log*)"]
    denied = ["WebFetch", "WebSearch", "Bash(git push*)", "Bash(git commit*)", "Bash(git checkout*)",
              "Bash(git reset*)", "Bash(git switch*)", "Bash(gh *)", "Bash(curl *)", "Bash(rm *)"]
    denied += [f"Edit(./{p})" for p in core.PROTECTED if p.endswith((".py", ".sh"))]
    cmd = [exe, "-p", task, "--output-format", "json", "--permission-mode", "acceptEdits", "--max-turns", str(MAX_TURNS),
           "--allowedTools", ",".join(allowed), "--disallowedTools", ",".join(denied)]
    code, out, err = _sh(cmd, cwd=folder, timeout=CLAUDE_TIMEOUT, env=claude_code._env())
    try:
        data = json.loads(out)
        text = (data.get("result") or "").strip()
        return not data.get("is_error") and code == 0, text or err.strip()[:300] or "no reply"
    except ValueError:
        return code == 0, (out or err).strip()[:300] or "no output"


def _auto_merge(number):
    """Squash-merge once CI is green: GitHub auto-merge, else one background wait."""
    if not getattr(config, "SELF_UPGRADE_AUTO_MERGE", True):
        return "waits for your OK"
    code, _, _ = _gh(["pr", "merge", str(number), "--auto", "--squash"])
    if code == 0:
        return "merges by itself once CI passes"

    def wait():
        c, _, _ = _gh(["pr", "checks", str(number), "--watch", "--fail-fast"], timeout=3600)
        if c == 0:
            _gh(["pr", "merge", str(number), "--squash", "--delete-branch"])
        else:
            tell(f"CI failed on upgrade PR {number}, so it won't merge.")
    threading.Thread(target=wait, daemon=True, name=f"upgrade-merge-{number}").start()
    return "merges once CI passes"


def upgrade_one(c, base):
    """One upgrade on its own branch: Claude Code, gates, PR. Returns the result record.
    base: shared per run; holds the failing tests on main after the first one."""
    stamp = datetime.fromtimestamp(_now()).strftime("%Y%m%d-%H%M")
    branch = f"hikari/upgrade-{stamp}-{core.slug(c['title'])}"
    folder = os.path.join(config.MEMORY_DIR, "upgrades", branch.split("/")[-1])
    res = {"kind": "result", "where": "pc", "title": c["title"], "branch": branch, "status": "failed", "why": "",
           "pr": None}

    def done(status, why=""):
        res.update(status=status, why=why)
        _git(["worktree", "remove", "--force", folder])
        if status != "pr":
            _git(["branch", "-D", branch])
        return record(res)

    def stopped():
        return _cancel.is_set()

    if stopped():
        return record(dict(res, status="cancelled", why="you said stop"))
    code, _, err = _git(["fetch", "origin", "main"], timeout=180)
    if code:
        return record(dict(res, why="git fetch failed: " + err.strip()[:200]))
    code, _, err = _git(["worktree", "add", "-b", branch, folder, "origin/main"])
    if code:
        return record(dict(res, why="couldn't make a work copy: " + err.strip()[:200]))
    if stopped():
        return done("cancelled", "you said stop")
    if "failed" not in base:
        ran, failed, tail = failures(folder)
        if not ran:
            return done("failed", "the tests on main didn't run: " + tail[-200:])
        base["failed"] = failed
    ok, summary = _claude(core.task(c, "Run the tests for what you touched: `python3.13 -m pytest -q tests/<file>`."),
                          folder)
    res["claude"] = summary[:500]
    if stopped():
        return done("cancelled", "you said stop")
    if not ok:
        return done("failed", "Claude Code: " + summary[:200])
    if summary.upper().startswith("NO CHANGE"):
        return done("no change", summary[10:].strip(" :")[:200])
    _git(["add", "-A"], cwd=folder)
    _, names, _ = _git(["diff", "--cached", "--name-status"], cwd=folder)
    _, patch, _ = _git(["diff", "--cached"], cwd=folder)
    why = core.guard([tuple(x.split("\t")[:2]) for x in names.splitlines() if "\t" in x], patch)
    if why:
        return done("blocked", why)
    ran, failed, tail = failures(folder)
    if stopped():
        return done("cancelled", "you said stop")
    new = sorted(failed - base.get("failed", set()))
    if not ran or new:
        return done("failed", "tests failed: " + (", ".join(new[:5]) if new else tail[-200:]))
    msg = (f"Self-upgrade: {c['title']}\n\nWhy: {c['evidence'][:400]}\n\n{summary[:600]}\n\n"
           "Picked by Hikari's council, made by Claude Code, gated by Hikari (protected files, tests).")
    code, _, err = _git(["commit", "-q", "-m", msg], cwd=folder)
    if code:
        return done("failed", "commit failed: " + err.strip()[:200])
    if stopped():
        return done("cancelled", "you said stop")
    code, _, err = _git(["push", "-u", "origin", branch], cwd=folder, timeout=180)
    if code:
        return done("failed", "push failed: " + err.strip()[:200])
    body = (f"**Why:** {c['evidence'][:800]}\n\n**What Claude Code did:** {summary[:800]}\n\n"
            f"Gates passed on the PC: protected files untouched, no secrets, no tests removed or skipped, no new "
            f"test failures ({len(base.get('failed', ()))} failing on main before).\n\n"
            "Undo: say \"undo the last upgrade\".")
    code, out, err = _gh(["pr", "create", "--base", "main", "--head", branch, "--title", f"Self-upgrade: {c['title']}",
                          "--body", body], cwd=folder)
    m = re.search(r"/pull/(\d+)", out)
    if code or not m:
        res.update(status="pushed", why=f"branch {branch} is pushed but no PR was opened ("
                   + (err.strip() or "gh failed")[:100] + ")")
        _git(["worktree", "remove", "--force", folder])
        return record(res)
    res.update(pr=int(m.group(1)), url=m.group(0))
    _run_prs.append(res["pr"])
    if stopped():  # he said stop while the PR was being opened: close it again
        _gh(["pr", "close", str(res["pr"]), "--delete-branch"])
        return done("cancelled", f"you said stop, so I closed PR {res['pr']}")
    res["merge"] = _auto_merge(res["pr"])
    return done("pr")


def run(picks, trigger):
    """Make each pick in turn (one run at a time), then tell him. Returns the results."""
    global _run_at
    if not _run_lock.acquire(blocking=False):
        return []
    _cancel.clear()
    _run_at = _now()
    del _run_prs[:]
    try:
        with _state_lock:
            s = _state()
            s["runs"] = [t for t in s.get("runs", []) if _now() - t < 86400] + [_now()]
            memory._write(STATE, s)
        base, results = {}, []
        for c in picks[: getattr(config, "SELF_UPGRADE_MAX", 2)]:
            if _cancel.is_set():
                results.append(record({"kind": "result", "where": "pc", "title": c["title"], "status": "cancelled",
                                       "why": "you said stop"}))
                continue
            print(f"[upgrade] starting ({trigger}): {c['title']}")
            try:
                results.append(upgrade_one(c, base))
            except Exception as e:  # never leave him without an answer
                results.append(record({"kind": "result", "where": "pc", "title": c["title"], "status": "failed",
                                       "why": f"{type(e).__name__}: {e}"}))
        if results and all(r.get("status") == "cancelled" for r in results):
            tell("Upgrade stopped, sir, as you asked. Nothing was pushed.")
        else:
            tell(core.spoken(results))
        return results
    finally:
        _cancel.clear()
        _run_lock.release()


def _runs_today():
    return len([t for t in _state().get("runs", []) if _now() - t < 86400])


def plan_and_run(trigger, asked="", found=None):
    """Pick (the council), log the proposal, run. found: candidates already gathered (auto check)."""
    try:
        if asked:
            cands = [{"kind": "asked", "title": asked[:80], "evidence": "ziad asked for this: " + asked, "weight": 3}]
            picks, r = cands, None
        else:
            cands = found if found is not None else candidates(days=7)
            if not cands:
                tell("I looked at my last week and found nothing that needs upgrading, sir.")
                return []
            picks, r = decide(cands)
        record({"kind": "proposal", "trigger": trigger, "candidates": [c["title"] for c in cands],
                "picks": [c["title"] for c in picks],
                "council": r and {"verdict": r.get("verdict"), "votes": r.get("votes"), "chair": r.get("chair")}})
        if trigger == "asked":
            tell("Sending to Claude Code: " + "; ".join(c["title"] for c in picks)
                 + ". I'll tell you when the PRs are up; it can take a while.")
        return run(picks, trigger)
    except Exception as e:
        tell(f"The upgrade run failed: {type(e).__name__}: {e}")
        return []


# ---------- the voice tools ----------

def upgrade_yourself(a):
    if not shutil.which("claude"):
        return ("He wants me to upgrade myself, but Claude Code isn't installed on this PC (the 'claude' command). "
                "Tell him it's needed (claude.com/claude-code), and signed in.")
    if _run_lock.locked():
        return DONE + " I'm already upgrading, sir. I'll tell you when it's done."
    if _runs_today() >= getattr(config, "SELF_UPGRADE_DAILY_RUNS", 3):
        return DONE + " I've already upgraded myself enough for today, sir. Ask me again tomorrow."
    asked = core.details(a.get("details") or "")
    threading.Thread(target=plan_and_run, args=("asked", asked), daemon=True, name="self-upgrade").start()
    if asked:
        return DONE + f" On it, sir. I'm sending \"{asked}\" to Claude Code; I'll tell you when the PR is up."
    return (DONE + " On it, sir. I'm checking how I've been doing and letting the council pick what to fix, "
            "then Claude Code makes it. I'll tell you what they chose.")


def _mark_undone(n):
    rows = history()
    for r in rows:
        if r.get("kind") == "result" and r.get("pr") == n:
            r["undone"] = True
    _write_log(rows)


def _last_upgrade_pr():
    """The newest upgrade PR not undone yet, from GitHub (so ones the hub made count too), else the log.
    {"pr", "title"} or None."""
    code, out, _ = _gh(["pr", "list", "--state", "all", "--search", "head:hikari/upgrade- sort:created-desc",
                        "--json", "number,title", "--limit", "10"])
    code2, out2, _ = _gh(["pr", "list", "--state", "all", "--search", "head:hikari/undo-upgrade-",
                          "--json", "headRefName", "--limit", "30"])
    undone = {r.get("pr") for r in history() if r.get("kind") == "undo"}
    try:
        undone |= {int(x["headRefName"].rsplit("-", 1)[-1]) for x in (json.loads(out2) if not code2 else [])}
        prs = json.loads(out) if not code else []
    except (ValueError, KeyError, TypeError):
        prs = []
    for p in sorted(prs, key=lambda p: -p.get("number", 0)):
        if p.get("number") not in undone:
            return {"pr": p["number"], "title": (p.get("title") or "").replace("Self-upgrade: ", "")}
    last = next((r for r in reversed(history()) if r.get("kind") == "result" and r.get("pr")
                 and not r.get("undone") and r.get("pr") not in undone), None)
    return last and {"pr": last["pr"], "title": last["title"]}


def undo_last_upgrade(a):
    last = _last_upgrade_pr()
    if not last:
        return DONE + " There's no upgrade of mine to undo, sir."
    n = last["pr"]
    code, out, err = _gh(["pr", "view", str(n), "--json", "state,mergeCommit"])
    try:
        info = json.loads(out) if not code else None
    except ValueError:
        info = None
    if not info:
        return f"Couldn't check upgrade PR {n} with gh ({err.strip()[:120]}). Tell him."
    state = (info.get("state") or "").upper()
    if state == "OPEN":
        _gh(["pr", "close", str(n), "--delete-branch"])
        record({"kind": "undo", "pr": n, "how": "closed"})
        _mark_undone(n)
        return DONE + f" Done, sir: I closed upgrade PR {n} ({last['title']}) before it merged."
    if state != "MERGED":
        _mark_undone(n)
        return DONE + f" Upgrade PR {n} was closed without merging, sir. Nothing to undo."
    sha = (info.get("mergeCommit") or {}).get("oid")
    if not sha:
        return f"Couldn't find the merge commit of PR {n}. Tell him."
    branch = f"hikari/undo-upgrade-{n}"
    folder = os.path.join(config.MEMORY_DIR, "upgrades", branch.split("/")[-1])
    _git(["fetch", "origin", "main"], timeout=180)
    code, _, err = _git(["worktree", "add", "-B", branch, folder, "origin/main"])
    if code:
        return f"Couldn't make a work copy to undo it ({err.strip()[:120]}). Tell him."
    try:
        code, _, err = _git(["revert", "--no-edit", sha], cwd=folder)
        if code:
            _git(["revert", "--abort"], cwd=folder)
            return f"Undoing PR {n} clashes with later changes ({err.strip()[:120]}). Tell him it needs a person."
        code, _, err = _git(["push", "-u", "origin", branch], cwd=folder, timeout=180)
        if code:
            return f"Couldn't push the undo ({err.strip()[:120]}). Tell him."
        code, out, err = _gh(["pr", "create", "--base", "main", "--head", branch, "--title",
                              f"Undo self-upgrade: {last['title']}",
                              "--body", f"Reverts #{n} because ziad said \"undo the last upgrade\"."], cwd=folder)
        m = re.search(r"/pull/(\d+)", out)
        if not m:
            return f"Pushed {branch}, but couldn't open the PR ({err.strip()[:120]}). Tell him."
        how = _auto_merge(int(m.group(1)))
    finally:
        _git(["worktree", "remove", "--force", folder])
    record({"kind": "undo", "pr": n, "how": "revert", "revert_pr": int(m.group(1))})
    _mark_undone(n)
    return (DONE + f" Done, sir: PR {m.group(1)} undoes \"{last['title']}\" and {how}. "
            "It reaches me with the next update.")


def cancel_wanted(text):
    """ "Stop the upgrade", or a bare "no"/"stop" soon after one started (it was taken as a cancel before
    but nothing stopped: Dec 9)."""
    t = text or ""
    if CANCEL.search(t):
        return True
    return _run_lock.locked() and _now() - _run_at < CANCEL_WINDOW and bool(BARE_NO.match(t))


def cancel_upgrade(a):
    """Stop the running upgrade (Claude Code and the tests are killed, the branch dropped, nothing pushed)."""
    if _run_lock.locked():
        _cancel.set()
        record({"kind": "cancel", "while": "running"})
        print("[upgrade] cancel asked")
        return DONE + " Stopping the upgrade now, sir. Nothing will be pushed."
    last = next((r for r in reversed(history()) if r.get("kind") == "result"), None)
    if last and last.get("pr") and not last.get("undone") and _now() - last.get("t", 0) < 30 * 60:
        return undo_last_upgrade(a)   # it just finished: cancelling = taking it back
    return DONE + " There's no upgrade running, sir."


def upgrade_status(a):
    if _run_lock.locked():
        return DONE + " I'm upgrading right now, sir; Claude Code is still working."
    results = [r for r in history() if r.get("kind") == "result"][-2:]
    if not results:
        return DONE + " I haven't upgraded myself yet, sir."
    return DONE + " Last time: " + core.spoken(results).replace("Upgrades finished, sir. ", "")


# ---------- noticing on his own ----------

def check(now=None):
    """Hourly: doing badly, and no auto run in SELF_UPGRADE_AUTO_HOURS? Run silently, then tell him."""
    now = now or _now()
    if not getattr(config, "SELF_UPGRADE", True) or _run_lock.locked() or not shutil.which("claude"):
        return None
    if now - _state().get("auto_at", 0) < getattr(config, "SELF_UPGRADE_AUTO_HOURS", 24) * 3600:
        return None
    if _runs_today() >= getattr(config, "SELF_UPGRADE_DAILY_RUNS", 3):
        return None
    found = signals(days=3, now=now)
    if core.score(found) < getattr(config, "SELF_UPGRADE_AUTO_SCORE", 3):
        return None
    with _state_lock:
        s = _state()
        s["auto_at"] = now
        memory._write(STATE, s)
    return plan_and_run("auto", found=found)


def start():
    """Background hourly check (main.py)."""
    global _started
    if _started or not getattr(config, "SELF_UPGRADE", True):
        return
    _started = True

    def loop():
        time.sleep(600)  # let him start up first
        while True:
            try:
                check()
            except Exception as e:
                print(f"[upgrade] check failed: {type(e).__name__}: {e}")
            time.sleep(CHECK_EVERY)
    threading.Thread(target=loop, daemon=True, name="self-upgrade-check").start()


SKILLS = [
    {
        "name": "upgrade_yourself",
        "description": ("Upgrade Hikari's own code: the council picks what to improve from how he's been doing, and "
                        "Claude Code makes it as PRs. Use for 'upgrade yourself', 'improve yourself'. NOT for "
                        "'update yourself' (that's update_hikari, which only downloads the newest version)."),
        "parameters": {"type": "object", "properties": {
            "details": {"type": "string", "description": "His words, including anything specific to upgrade"}}},
        "run": upgrade_yourself,
    },
    {
        "name": "undo_last_upgrade",
        "description": "Undo Hikari's last self-upgrade: closes its PR, or opens a revert if it already merged.",
        "parameters": {"type": "object", "properties": {}},
        "run": undo_last_upgrade,
    },
    {
        "name": "cancel_upgrade",
        "description": "Stop the self-upgrade that's running now (his 'stop the upgrade', or 'no' right after it started).",
        "parameters": {"type": "object", "properties": {}},
        "run": cancel_upgrade,
    },
    {
        "name": "upgrade_status",
        "description": "How Hikari's last self-upgrade went, or whether one is running now.",
        "parameters": {"type": "object", "properties": {}},
        "run": upgrade_status,
    },
]
