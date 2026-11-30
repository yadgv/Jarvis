"""Hikari keeps himself up to date from GitHub releases, and rolls back a bad one.

Every merge to main that passes the tests becomes a release (a "v..." tag, see
.github/workflows/release.yml). When Hikari starts (the PC, gui.py / main.py)
or the room hub starts and every night at 3 (hub/nano_hub.py):

  1. git fetch, find the newest release tag on origin/main.
  2. If it's newer than what's here, fast-forward to it (your own edits are
     stashed and put back), re-install requirements.txt if it changed (PC only),
     and restart.
  3. If the new version then stops twice before it has run for a minute,
     go back to the previous version, skip that release, and say so.

Only on the main branch of a git checkout; HIKARI_NO_UPDATE=1 turns it off.
Your memory/, .env and settings are not in git, so updates never touch them.
Kept to Python 3.8 and the standard library: the Nano runs this too.
"""
import json
import os
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
PC_STATE = os.path.join(HERE, "memory", "update_state.json")
HEALTHY_AFTER = 60  # seconds a new version must run before it counts as good
CRASHES_TO_ROLL_BACK = 2


def log(*a):
    print("[update]", *a, flush=True)


def git(*args, timeout=60):
    """git's output, or None if it failed."""
    flags = {"creationflags": 0x08000000} if os.name == "nt" else {}  # no console window on Windows
    try:
        r = subprocess.run(["git", "-C", HERE] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=timeout, **flags)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def load(path) -> dict:
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(path, state):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f)
    os.replace(tmp, path)


def _file_hash(rel):
    try:
        import hashlib
        with open(os.path.join(HERE, rel), "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()
    except OSError:
        return None


def latest_release(state):
    """(tag, commit) of the newest release on origin/main, skipping ones that went bad."""
    if git("fetch", "--quiet", "--tags", "origin", timeout=30) is None:
        return None, None
    excludes = []
    for bad in state.get("bad", []):
        excludes += ["--exclude", bad]
    tag = git("describe", "--tags", "--abbrev=0", "--match", "v*", *excludes, "origin/main")
    if not tag:
        return None, None
    return tag, git("rev-parse", tag + "^{commit}")


def update(state, pip=True) -> str:
    """Move to the newest release. A sentence saying what happened, or "" if nothing did."""
    head = git("rev-parse", "HEAD")
    if not head or git("symbolic-ref", "--short", "HEAD") != "main":
        return ""
    tag, target = latest_release(state)
    if not target or target == head:
        return ""
    if git("merge-base", "--is-ancestor", head, target) is None:
        log("this copy has commits that aren't on GitHub: not updating")
        return ""
    old_req = _file_hash("requirements.txt")
    stashed = bool(git("status", "--porcelain", "--untracked-files=no"))
    if stashed and git("stash", "push", "--quiet", "-m", "hikari-update") is None:
        return ""
    moved = git("merge", "--ff-only", "--quiet", target) is not None
    note = ""
    if stashed and git("stash", "pop", "--quiet") is None:
        git("reset", "--hard", "--quiet")  # the stash keeps the edits that clashed
        note = " Your own edits clashed with it, so they're saved in git stash."
    if not moved:
        return ""
    state.update(previous=head, current=target, tag=tag, fresh=True, starts=0)
    if pip and old_req != _file_hash("requirements.txt"):
        log("requirements.txt changed: installing")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r",
                            os.path.join(HERE, "requirements.txt")], timeout=900)
        except (OSError, subprocess.SubprocessError) as e:
            log("pip install failed:", e)
    log("updated to", tag)
    return "I've updated myself to {}.{}".format(tag, note)


def roll_back(state) -> str:
    """Back to the version before the last update, and skip that release from now on."""
    prev = state.get("previous")
    if not prev or git("reset", "--keep", "--quiet", prev) is None:
        return ""
    if state.get("tag"):
        state.setdefault("bad", []).append(state["tag"])
    log("rolled back from", state.get("tag"), "to", prev[:8])
    state.update(current=prev, fresh=False, starts=0, previous=None)
    return "I went back to my previous version, sir, because {} kept failing.".format(state.get("tag") or "the update")


def restart():
    log("restarting")
    sys.stdout.flush()
    if os.name == "nt":  # execv mangles paths with spaces on Windows
        subprocess.Popen([sys.executable] + sys.argv, cwd=os.getcwd())
        os._exit(0)
    os.execv(sys.executable, [sys.executable] + sys.argv)


def _healthy_later(path):
    def done():
        state = load(path)
        if state.get("fresh"):
            state.update(fresh=False, starts=0)
            save(path, state)
            log("new version is running fine")
    t = threading.Timer(HEALTHY_AFTER, done)
    t.daemon = True
    t.start()


def on_start(path=PC_STATE, pip=True, check=True):
    """Call first thing at launch. May restart the program (after an update or a rollback)."""
    if os.environ.get("HIKARI_NO_UPDATE") or not os.path.isdir(os.path.join(HERE, ".git")):
        return
    state = load(path)
    head = git("rev-parse", "HEAD")
    if not head:
        return
    if state.get("fresh") and state.get("current") == head:
        state["starts"] = state.get("starts", 0) + 1
        if state["starts"] > CRASHES_TO_ROLL_BACK:
            state["note"] = roll_back(state)
            save(path, state)
            if state["note"]:
                restart()
            return
        save(path, state)
        _healthy_later(path)
        return  # don't stack another update on one that's still being tried
    if check:
        note = update(state, pip=pip)
        if note:
            state["note"] = note
            save(path, state)
            restart()


def pop_note(path=PC_STATE) -> str:
    """What to say about the last update or rollback (once)."""
    state = load(path)
    note = state.pop("note", "")
    if note:
        save(path, state)
    return note


# ---------- voice tools (PC) ----------

def update_now(a=None) -> str:
    state = load(PC_STATE)
    note = update(state)
    if not note:
        return "Already on the newest release (or no update could be done right now)."
    state["note"] = ""
    state["fresh"] = False  # it ran fine here already; the restart picks it up
    save(PC_STATE, state)
    return note + " Restart me to use it."


def roll_back_now(a=None) -> str:
    state = load(PC_STATE)
    note = roll_back(state)
    save(PC_STATE, state)
    return (note.replace("kept failing", "was the latest") + " Restart me to use it.") if note else \
        "There's no earlier version to go back to."


SKILLS = [
    {
        "name": "update_hikari",
        "description": "Update Hikari (yourself) to the newest release from GitHub now. Use for 'update yourself', 'check for updates'.",
        "parameters": {"type": "object", "properties": {}},
        "run": update_now,
    },
    {
        "name": "roll_back_update",
        "description": "Go back to Hikari's previous version after an update. Use for 'roll back', 'undo the update'.",
        "parameters": {"type": "object", "properties": {}},
        "run": roll_back_now,
    },
]
