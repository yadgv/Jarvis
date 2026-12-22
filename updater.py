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
Your memory/, .env and settings are not in git, so updates never touch them; a
zip of their small files is still kept first (backups/pre-update-*.zip, newest 3).
The hub's nightly update only takes a release that's been out a day (min_age), so
the PC tries it first, and rolls back one that restarts 3 times in 10 minutes.
Never `apt upgrade` here: a new kernel breaks the Nano's out-of-tree Wi-Fi driver.
Kept to Python 3.8 and the standard library: the Nano runs this too.
"""
import json
import os
import subprocess
import sys
import threading
import time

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


def latest_release(state, min_age=0, now=None):
    """(tag, commit) of the newest release on origin/main, skipping ones that went bad.
    min_age: only releases at least this many seconds old (the hub lets the PC try them first)."""
    if git("fetch", "--quiet", "--tags", "origin", timeout=30) is None:
        return None, None
    if min_age:
        listing = git("for-each-ref", "--merged", "origin/main", "--sort=-v:refname",
                      "--format=%(refname:short) %(creatordate:unix)", "refs/tags/v*") or ""
        cutoff = (now or time.time()) - min_age
        for line in listing.splitlines():
            tag, _, when = line.partition(" ")
            if tag not in state.get("bad", []) and when.isdigit() and int(when) <= cutoff:
                return tag, git("rev-parse", tag + "^{commit}")
        return None, None
    excludes = []
    for bad in state.get("bad", []):
        excludes += ["--exclude", bad]
    tag = git("describe", "--tags", "--abbrev=0", "--match", "v*", *excludes, "origin/main")
    if not tag:
        return None, None
    return tag, git("rev-parse", tag + "^{commit}")


def backup(folder, tag, keep=3):
    """Zip the small top-level files of folder (memory, settings, keys) before an update."""
    try:
        import zipfile
        if not folder or not os.path.isdir(folder):
            return
        out_dir = os.path.join(folder, "backups")
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, "pre-update-{}.zip".format(tag or "unknown"))
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for name in os.listdir(folder):
                p = os.path.join(folder, name)
                if os.path.isfile(p) and os.path.getsize(p) < 5 * 1024 * 1024:
                    z.write(p, name)
        old = sorted((f for f in os.listdir(out_dir) if f.startswith("pre-update-")),
                     key=lambda f: os.path.getmtime(os.path.join(out_dir, f)))
        for f in old[:-keep]:
            os.remove(os.path.join(out_dir, f))
    except Exception as e:  # a backup problem must never block the update
        log("backup before update failed:", e)


def update(state, pip=True, min_age=0, backup_dir=None) -> str:
    """Move to the newest release. A sentence saying what happened, or "" if nothing did.
    backup_dir: zip its files first (default: the PC's memory/ folder)."""
    head = git("rev-parse", "HEAD")
    if not head or git("symbolic-ref", "--short", "HEAD") != "main":
        return ""
    tag, target = latest_release(state, min_age)
    if not target or target == head:
        return ""
    if git("merge-base", "--is-ancestor", head, target) is None:
        log("this copy has commits that aren't on GitHub: not updating")
        return ""
    backup(backup_dir or os.path.join(HERE, "memory"), tag)
    old_req = _file_hash("requirements.txt")
    stashed = bool(git("status", "--porcelain", "--untracked-files=no"))
    # -c name/email: a Nano has no git identity, and without one `git stash` fails, so a Nano with any edited
    # file never updated again and "update yourself" said "already up to date" (Dec 21).
    if stashed and git("-c", "user.name=Hikari", "-c", "user.email=hikari@localhost",
                       "stash", "push", "--quiet", "-m", "hikari-update") is None:
        log("couldn't set the local edits aside (git stash failed): not updating")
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


def _close_on_exec(fd_dir="/proc/self/fd"):
    """execv keeps every file open that isn't close-on-exec, and OpenCV's webcam isn't: after each update the hub
    held its own camera as "busy" and had to reset the USB port to see again (Dec 22)."""
    try:
        fds = [int(f) for f in os.listdir(fd_dir) if f.isdigit()]
    except OSError:
        return
    for fd in fds:
        if fd > 2:
            try:
                os.set_inheritable(fd, False)
            except OSError:
                pass  # (the listing's own, already closed)


def restart():
    log("restarting")
    sys.stdout.flush()
    if os.name == "nt":  # execv mangles paths with spaces on Windows
        subprocess.Popen([sys.executable] + sys.argv, cwd=os.getcwd())
        os._exit(0)
    _close_on_exec()
    os.execv(sys.executable, [sys.executable] + sys.argv)


def _healthy_later(path, after=HEALTHY_AFTER):
    def done():
        state = load(path)
        if state.get("fresh"):
            state.update(fresh=False, starts=0)
            save(path, state)
            log("new version is running fine")
    t = threading.Timer(after, done)
    t.daemon = True
    t.start()


def on_start(path=PC_STATE, pip=True, check=True, healthy_after=None):
    """Call first thing at launch. May restart the program (after an update or a rollback).
    healthy_after: seconds a new version must run before it counts as good (hub: 10 min, so
    a hang that the systemd watchdog restarts counts too)."""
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
        if healthy_after:
            _healthy_later(path, healthy_after)
        else:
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


# ---------- while running (PC) ----------
# Dec 10: the PC only updated when Hikari started, so a release merged while he was running
# (pictures, #280) wasn't there when ziad asked for one. Now it looks every half hour and takes a
# new release when nobody has used the PC or talked to Hikari for a while, then restarts.
CHECK_EVERY = 1800
IDLE_FOR = 600
last_turn = [0.0]   # brain/llm.py sets this at every request


def _input_idle() -> float:
    """Seconds since the last key or mouse input (Windows), or a large number elsewhere."""
    if os.name != "nt":
        return float("inf")
    try:
        import ctypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) / 1000.0
    except Exception:
        return 0.0


def idle(now=None) -> bool:
    now = time.time() if now is None else now
    if now - last_turn[0] < IDLE_FOR or _input_idle() < IDLE_FOR:
        return False
    try:
        from skills import background   # never cut off a job he's waiting on
        return not background.active()
    except Exception:
        return True


def check_while_running(path=PC_STATE, now=None) -> str:
    """One look: take a newer release if he's idle. Returns the note (and restarts) or ""."""
    if os.environ.get("HIKARI_NO_UPDATE") or not os.path.isdir(os.path.join(HERE, ".git")) or not idle(now):
        return ""
    state = load(path)
    if state.get("fresh"):
        return ""   # the last update is still being tried
    note = update(state)
    if note:
        state["note"] = note
        save(path, state)
        restart()
    return note


def start_watch(every=CHECK_EVERY):
    def loop():
        while True:
            time.sleep(every)
            try:
                check_while_running()
            except Exception as e:
                log("update check failed:", e)
    threading.Thread(target=loop, daemon=True, name="update-watch").start()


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
