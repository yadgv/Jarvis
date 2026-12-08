"""Self-upgrade from the room hub (Dec 8, ziad): "upgrade yourself" said to the hub.

- PC on: the hub hands it to PC Hikari (skills/self_upgrade.py does it there, with the full test suite).
- PC off: it waits in ~/.jarvis-hub/upgrade_queue.json. As soon as the PC reports in, it's handed over.
  If the PC stays off HUB_UPGRADE_WAIT_H hours (default 3), the hub does it itself:
  candidates from its own request log + journal (upgrade_core.signals) and the vault's Known issues,
  the council (free models) picks up to 2, Claude Code runs in its Docker container (hub/install_claude_hub.sh,
  ~/.jarvis-hub/claude-work, his Claude plan) on a git worktree of ~/Jarvis on a new branch, the same
  gate as the PC (upgrade_core.guard: protected files, secrets, removed/skipped tests, size), then push and
  a PR through the GitHub API with HUB_GITHUB_TOKEN (keys.env; a fine-grained token for this repo only:
  Contents + Pull requests read/write). The PR merges once GitHub CI passes (the full tests run there; the
  Nano can't run them). Each Claude Code job counts toward hub_claude's monthly cap.
- "undo the last upgrade": PC on = the PC does it; PC off = the hub closes the PR, or opens a revert PR.
Everything goes in the activity log ("update me") and to Telegram.
Python 3.8, stdlib + requests.
"""
import json
import os
import re
import subprocess
import threading
import time

import requests

import hub_claude

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys  # noqa: E402
sys.path.insert(0, ROOT)
import upgrade_core as core  # noqa: E402

WAIT_H = float(os.getenv("HUB_UPGRADE_WAIT_H", "3"))
API = "https://api.github.com"
CLAUDE_TIMEOUT = 40 * 60
MERGE_WAIT = 90 * 60
GOOD = ("success", "skipped", "neutral")


def _sh(cmd, cwd=None, timeout=600, env=None):
    try:
        p = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=timeout, env=env)
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return 124, "", "timed out after {} s".format(timeout)
    except Exception as e:  # noqa: BLE001
        return 127, "", "{}: {}".format(type(e).__name__, e)


class HubUpgrader:
    def __init__(self, folder, activity, get_keys, ping, pc_up, pc_ask, log=print, stats_file=None,
                 members=None, convene=None, sh=None, http=None, repo=ROOT):
        self.folder, self.activity, self.keys, self.ping = folder, activity, get_keys, ping
        self.pc_up, self.pc_ask, self.log = pc_up, pc_ask, log
        self.stats_file = stats_file
        self.members, self.convene = members, convene
        self.sh = sh or _sh
        self.http = http or requests
        self.repo = repo
        self.queue_path = os.path.join(folder, "upgrade_queue.json")
        self.lock = threading.Lock()
        self.runner = os.path.join(folder, "claude-work")

    # ---- the queue ----

    def queued(self):
        try:
            with open(self.queue_path, encoding="utf-8") as f:
                q = json.load(f)
            return q if isinstance(q, dict) and q.get("text") else None
        except (OSError, ValueError):
            return None

    def _set_queue(self, q):
        try:
            if q:
                os.makedirs(self.folder, exist_ok=True)
                with open(self.queue_path, "w", encoding="utf-8") as f:
                    json.dump(q, f)
            elif os.path.exists(self.queue_path):
                os.remove(self.queue_path)
        except OSError as e:
            self.log("upgrade queue: {}".format(e))

    def _tell(self, text, failed=False):
        self.log("upgrade:", text)
        try:
            self.activity.add("upgrade", text, important=True, failed=failed)
        except Exception as e:  # noqa: BLE001
            self.log("activity log: {}".format(e))
        try:
            self.ping("Hikari self-upgrade (hub): " + text)
        except Exception as e:  # noqa: BLE001
            self.log("ping: {}".format(e))

    def answer(self, text):
        """The hub's reply to "upgrade yourself" / "undo the last upgrade", or None if it isn't one."""
        undo = bool(core.UNDO.search(text or ""))
        if not undo and not core.UPGRADE.search(text or ""):
            return None
        if self.pc_up():
            reply = self.pc_ask(text)
            if reply:
                return reply
        if undo:
            if self._token():
                threading.Thread(target=self.undo, daemon=True, name="hub-undo-upgrade").start()
                return "Your PC is off, so I'm undoing the last upgrade from here, sir. I'll tell you when it's done."
            self._set_queue({"text": text, "at": time.time()})
            return "Your PC is off, sir. I'll have it undo the last upgrade as soon as it's back on."
        self._set_queue({"text": text, "at": time.time()})
        self.activity.add("upgrade", "You asked me to upgrade myself; waiting for the PC")
        return ("Your PC is off, sir, so I'll pass that on when it's back. If it stays off for {} hours, "
                "I'll do the upgrade from here.").format(int(WAIT_H) if WAIT_H == int(WAIT_H) else WAIT_H)

    def tick(self, now=None):
        """Every few minutes: hand a queued ask to the PC when it's on; after WAIT_H hours, do it here."""
        q = self.queued()
        if not q:
            return None
        now = now or time.time()
        if self.pc_up():
            self._set_queue(None)
            threading.Thread(target=self.pc_ask, args=(q["text"],), daemon=True, name="hub-upgrade-handoff").start()
            self.activity.add("upgrade", "Handed your upgrade request to the PC")
            return "pc"
        if core.UNDO.search(q["text"]) or now - q.get("at", now) < WAIT_H * 3600:
            return None
        self._set_queue(None)
        threading.Thread(target=self.run, args=(q["text"],), daemon=True, name="hub-upgrade").start()
        return "hub"

    # ---- doing it on the hub ----

    def _token(self):
        return (self.keys() or {}).get("HUB_GITHUB_TOKEN") or ""

    def _owner_repo(self):
        code, out, _ = self.sh(["git", "remote", "get-url", "origin"], cwd=self.repo)
        m = re.search(r"github\.com[:/]([^/]+)/([^/.\s]+)", out or "")
        return (m.group(1), m.group(2)) if m else ("yadgv", "Jarvis")

    def _gh(self, method, path, **kw):
        headers = {"Authorization": "Bearer " + self._token(), "Accept": "application/vnd.github+json"}
        r = self.http.request(method, API + path, headers=headers, timeout=30, **kw)
        try:
            data = r.json()
        except ValueError:
            data = {}
        return r.status_code, data

    def _git_env(self):
        """git push reads the token from the environment through a tiny askpass script, never argv."""
        path = os.path.join(self.folder, "git-askpass.sh")
        if not os.path.exists(path):
            with open(path, "w") as f:
                f.write('#!/bin/sh\ncase "$1" in Username*) echo x-access-token ;; *) echo "$HUB_GIT_TOKEN" ;; esac\n')
            os.chmod(path, 0o700)
        env = dict(os.environ, GIT_ASKPASS=path, HUB_GIT_TOKEN=self._token(), GIT_TERMINAL_PROMPT="0")
        return env

    def _journal(self, days):
        code, out, _ = self.sh(["journalctl", "-u", "jarvis-hub", "--since", "{} days ago".format(days),
                                "--no-pager", "-o", "cat"], timeout=60)
        return [x for x in out.splitlines() if "arecord" not in x] if code == 0 else []

    def candidates(self, text, days=7):
        asked = core.details(text)
        if asked:
            return [{"kind": "asked", "title": asked[:80], "evidence": "ziad asked for this: " + asked, "weight": 3}]
        import stats_log
        out = core.signals(stats_log.load(self.stats_file, days=days) if self.stats_file else [],
                           self._journal(days), days)
        try:
            with open(os.path.join(self.repo, "Hikari", "40 Decisions", "Known issues.md"), encoding="utf-8") as f:
                issues = [ln[6:].strip() for ln in f if ln.startswith("- [ ] ")]
        except OSError:
            issues = []
        for i in issues[:3]:
            out.append({"kind": "issue", "title": i[:80], "evidence": "open in the vault's Known issues: " + i[:300],
                        "weight": 1})
        return out

    def run(self, text):
        """Pick and make up to 2 upgrades from the hub. Returns the results."""
        if not self.lock.acquire(False):
            return []
        try:
            keys = self.keys() or {}
            missing = []
            if not (os.path.isfile(self.runner) and os.access(self.runner, os.X_OK)):
                missing.append("Claude Code on the hub (run hub/install_claude_hub.sh again)")
            if not self._token():
                missing.append("HUB_GITHUB_TOKEN in keys.env")
            if missing:
                self._tell("I couldn't upgrade from the hub: it needs " + " and ".join(missing) + ".", failed=True)
                return []
            cands = self.candidates(text)
            if not cands:
                self._tell("I looked at my week and found nothing that needs upgrading.")
                return []
            members = self.members if self.members is not None else council_members(keys)
            picks, r = core.decide(cands, 2, members, convene=self.convene)
            self.activity.add("upgrade", "The council picked: " + "; ".join(c["title"] for c in picks)
                              + (" (votes {})".format(r.get("votes")) if r else ""))
            results = []
            for c in picks:
                why = hub_claude.over_cap(keys)
                if why:
                    results.append({"title": c["title"], "status": "failed", "why": why})
                    break
                results.append(self.upgrade_one(c))
            self._tell(core.spoken(results), failed=not any(x.get("status") == "pr" for x in results))
            return results
        except Exception as e:  # noqa: BLE001
            self._tell("The upgrade run failed: {}: {}".format(type(e).__name__, e), failed=True)
            return []
        finally:
            self.lock.release()

    def upgrade_one(self, c):
        stamp = time.strftime("%Y%m%d-%H%M")
        branch = "hikari/upgrade-{}-hub-{}".format(stamp, core.slug(c["title"]))
        work = os.path.join(self.folder, "upgrades", branch.split("/")[-1])
        res = {"title": c["title"], "status": "failed", "why": "", "pr": None, "where": "hub"}

        def done(status, why=""):
            res.update(status=status, why=why)
            self.sh(["git", "worktree", "remove", "--force", work], cwd=self.repo)
            if status != "pr":
                self.sh(["git", "branch", "-D", branch], cwd=self.repo)
            return res

        code, _, err = self.sh(["git", "fetch", "origin", "main"], cwd=self.repo, timeout=180)
        if code:
            return dict(res, why="git fetch failed: " + err.strip()[:150])
        code, _, err = self.sh(["git", "worktree", "add", "-b", branch, work, "origin/main"], cwd=self.repo)
        if code:
            return dict(res, why="couldn't make a work copy: " + err.strip()[:150])
        task = core.task(c, "This runs on the room hub, which can't run the full test suite; GitHub CI runs it "
                            "before anything merges. You may run `python3 -m py_compile <file>` on what you change.")
        u = hub_claude.usage()
        code, out, err = self.sh([self.runner, work, "-p", task, "--output-format", "json", "--permission-mode",
                                  "acceptEdits", "--max-turns", "60", "--allowedTools",
                                  "Read,Edit,Write,Glob,Grep,Bash(python3 *),Bash(git diff*),Bash(git status*)",
                                  "--disallowedTools", "WebFetch,WebSearch,Bash(git push*),Bash(git commit*),"
                                  "Bash(curl *),Bash(rm *)"], timeout=CLAUDE_TIMEOUT)
        u["calls"] += 1
        hub_claude._save(u)
        try:
            data = json.loads(out)
            summary = (data.get("result") or "").strip()
            ok = code == 0 and not data.get("is_error")
        except ValueError:
            summary, ok = (out or err).strip()[:300], False
        res["claude"] = summary[:500]
        if not ok:
            return done("failed", "Claude Code: " + (summary or err.strip())[:150])
        if summary.upper().startswith("NO CHANGE"):
            return done("no change", summary[10:].strip(" :")[:200])
        self.sh(["git", "add", "-A"], cwd=work)
        _, names, _ = self.sh(["git", "diff", "--cached", "--name-status"], cwd=work)
        _, patch, _ = self.sh(["git", "diff", "--cached"], cwd=work)
        why = core.guard([tuple(x.split("\t")[:2]) for x in names.splitlines() if "\t" in x], patch)
        if why:
            return done("blocked", why)
        msg = ("Self-upgrade (hub): {}\n\nWhy: {}\n\n{}\n\nPicked by Hikari's council, made by Claude Code on the "
               "room hub, gated by Hikari; GitHub CI runs the tests.").format(c["title"], c["evidence"][:400],
                                                                             summary[:600])
        code, _, err = self.sh(["git", "-c", "user.name=Hikari (room hub)", "-c", "user.email=hikari@localhost",
                                "commit", "-q", "-m", msg], cwd=work)
        if code:
            return done("failed", "commit failed: " + err.strip()[:150])
        owner, repo = self._owner_repo()
        code, _, err = self.sh(["git", "push", "https://github.com/{}/{}.git".format(owner, repo),
                                "{0}:refs/heads/{0}".format(branch)], cwd=work, timeout=180, env=self._git_env())
        if code:
            return done("failed", "push failed: " + err.strip()[:150])
        status, pr = self._gh("POST", "/repos/{}/{}/pulls".format(owner, repo), json={
            "title": "Self-upgrade: " + c["title"], "head": branch, "base": "main",
            "body": "**Why:** {}\n\n**What Claude Code did (on the room hub):** {}\n\nGated on the hub: protected "
                    "files untouched, no secrets, no tests removed or skipped. GitHub CI runs the tests before it "
                    "merges.\n\nUndo: say \"undo the last upgrade\".".format(c["evidence"][:800], summary[:800])})
        if status != 201:
            return done("failed", "branch pushed but the PR wasn't opened ({})".format(status))
        res.update(pr=pr.get("number"), url=pr.get("html_url"), merge="merges once CI passes")
        threading.Thread(target=self.merge_when_green, args=(owner, repo, pr.get("number"), pr["head"]["sha"]),
                         daemon=True, name="hub-upgrade-merge").start()
        return done("pr")

    def merge_when_green(self, owner, repo, number, sha, sleep=time.sleep, wait=MERGE_WAIT):
        """Poll the PR's checks; squash-merge when all passed; tell him if they failed. True if merged."""
        waited = 0
        while waited <= wait:
            sleep(120)
            waited += 120
            status, data = self._gh("GET", "/repos/{}/{}/commits/{}/check-runs".format(owner, repo, sha))
            runs = (data or {}).get("check_runs") or []
            if status != 200 or not runs or any(r.get("status") != "completed" for r in runs):
                continue
            if all(r.get("conclusion") in GOOD for r in runs):
                status, _ = self._gh("PUT", "/repos/{}/{}/pulls/{}/merge".format(owner, repo, number),
                                     json={"merge_method": "squash"})
                if status == 200:
                    self._tell("Upgrade PR {} passed CI and is merged; it arrives with tonight's update.".format(number))
                    return True
            self._tell("Upgrade PR {} didn't pass CI, so it won't merge.".format(number), failed=True)
            return False
        self._tell("Upgrade PR {} is still waiting on CI; it'll need a look.".format(number), failed=True)
        return False

    def undo(self):
        """PC off: close the last upgrade PR, or open a revert of it. Returns what was said."""
        owner, repo = self._owner_repo()
        status, found = self._gh("GET", "/search/issues", params={
            "q": "repo:{}/{} is:pr head:hikari/upgrade- sort:created-desc".format(owner, repo), "per_page": 10})
        _, undone = self._gh("GET", "/search/issues", params={
            "q": "repo:{}/{} is:pr \"Undo self-upgrade\" in:title".format(owner, repo), "per_page": 30})
        done_ns = {int(n) for i in (undone or {}).get("items") or [] for n in re.findall(r"#(\d+)", i.get("body") or "")}
        items = [i for i in (found or {}).get("items") or [] if i.get("number") not in done_ns]
        if status != 200 or not items:
            msg = "There's no upgrade of mine to undo."
            self._tell(msg)
            return msg
        n = items[0]["number"]
        _, pr = self._gh("GET", "/repos/{}/{}/pulls/{}".format(owner, repo, n))
        if pr.get("state") == "open":
            self._gh("PATCH", "/repos/{}/{}/pulls/{}".format(owner, repo, n), json={"state": "closed"})
            msg = "I closed upgrade PR {} before it merged.".format(n)
        elif not pr.get("merged"):
            msg = "Upgrade PR {} was closed without merging; nothing to undo.".format(n)
        else:
            msg = self._revert(owner, repo, n, pr.get("merge_commit_sha"), pr.get("title", ""))
        self._tell(msg)
        return msg

    def _revert(self, owner, repo, n, sha, title):
        branch = "hikari/undo-upgrade-{}".format(n)
        work = os.path.join(self.folder, "upgrades", branch.split("/")[-1])
        self.sh(["git", "fetch", "origin", "main"], cwd=self.repo, timeout=180)
        code, _, err = self.sh(["git", "worktree", "add", "-B", branch, work, "origin/main"], cwd=self.repo)
        if code:
            return "I couldn't undo PR {}: {}".format(n, err.strip()[:100])
        try:
            code, _, err = self.sh(["git", "-c", "user.name=Hikari (room hub)", "-c", "user.email=hikari@localhost",
                                    "revert", "--no-edit", sha], cwd=work)
            if code:
                self.sh(["git", "revert", "--abort"], cwd=work)
                return "Undoing PR {} clashes with later changes; it needs a person.".format(n)
            code, _, err = self.sh(["git", "push", "-f", "https://github.com/{}/{}.git".format(owner, repo),
                                    "{0}:refs/heads/{0}".format(branch)], cwd=work, timeout=180, env=self._git_env())
            if code:
                return "I couldn't push the undo of PR {}.".format(n)
            _, head = self.sh(["git", "rev-parse", "HEAD"], cwd=work)[:2]
            status, pr = self._gh("POST", "/repos/{}/{}/pulls".format(owner, repo), json={
                "title": "Undo self-upgrade: " + title.replace("Self-upgrade: ", ""), "head": branch, "base": "main",
                "body": "Reverts #{} because ziad said \"undo the last upgrade\" (from the room hub).".format(n)})
            if status != 201:
                return "I pushed the undo of PR {}, but couldn't open its PR.".format(n)
            threading.Thread(target=self.merge_when_green, args=(owner, repo, pr["number"], head.strip()),
                             daemon=True, name="hub-undo-merge").start()
            return "PR {} undoes upgrade PR {} and merges once CI passes.".format(pr["number"], n)
        finally:
            self.sh(["git", "worktree", "remove", "--force", work], cwd=self.repo)

    def loop(self, sleep=time.sleep):
        while True:
            sleep(300)
            try:
                self.tick()
            except Exception as e:  # noqa: BLE001
                self.log("upgrade tick failed: {}".format(e))


def council_members(keys):
    import council
    return council.members_from_keys(keys)
