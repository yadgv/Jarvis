"""Hand coding jobs to Claude Code by voice: "Hikari, ask Claude Code to fix the timer bug".

Idea from OpenLive (github.com/katipally/openlive, Apache-2.0), which
voice-drives coding agents. Runs the `claude` command line in print mode
(`claude -p`) inside one of the folders in CLAUDE_CODE_PROJECTS, in the
background. When it finishes Hikari says a short summary, and the full answer
goes to Telegram if the bot is set up.

Like email replies, a task only starts after Hikari has read it back and you
said yes in a later turn. Needs Claude Code installed and signed in
(docs.claude.com/claude-code).

"Build me a pomodoro timer app" makes a new folder in Documents/Jarvis apps
and has Claude Code build a small app or web page there (one index.html when
it can, so it just opens in the browser). When it's done Hikari opens it, and
the folder becomes a project, so "add a dark mode to my pomodoro app" works
later.

"Think hard about ..." sends one hard question to Claude Code too (think_hard):
no files, no tools, just his Claude plan's brain instead of the free ones. Same
rule as everything paid: Hikari asks first and only runs it on a yes in a later
turn (unless he turned "Ask before using paid AI" off). The room hub gets it
for free: when the PC is on, the hub hands his words to the PC anyway."""
import json
import os
import re
import shutil
import subprocess
import threading
import time

import config
import skills
from skills import timers

PROJECTS = dict(getattr(config, "CLAUDE_CODE_PROJECTS", {}))
APPS_FOLDER = "Jarvis apps"
INSTALL = ("Claude Code isn't installed on this PC (the 'claude' command wasn't found). Tell him to install it: "
           "in PowerShell run  irm https://claude.ai/install.ps1 | iex  then run  claude  once to sign in.")
APP_TASK = (
    "Build this for me in this empty folder: {what}.\n"
    "- Keep it small and self-contained. Unless I asked for something else, make it a single index.html "
    "with the CSS and JavaScript inside, no build step and no internet needed, so it opens by double-clicking.\n"
    "- If it has to be Python, use only the standard library (tkinter for windows) and name the file main.py.\n"
    "- Make it look clean and modern, and work with mouse and keyboard.\n"
    "- Add a short README.md saying what it does and how to open it.\n"
    "- Don't install anything and don't touch files outside this folder.\n"
    "When you're done, reply with two sentences: what you built and how to use it."
)
PERMISSION_MODE = getattr(config, "CLAUDE_CODE_PERMISSION_MODE", "acceptEdits")
TIMEOUT_MINUTES = getattr(config, "CLAUDE_CODE_TIMEOUT_MINUTES", 30)
DRAFT_MINUTES = 10
THINK_MODEL = getattr(config, "CLAUDE_THINK_MODEL", "")      # "" = his Claude Code default
THINK_TIMEOUT = getattr(config, "CLAUDE_THINK_TIMEOUT", 100)  # the hub waits 120 s for the PC
THINK_DONE = "Claude's answer:"
THINK_TASK = ("Think this through carefully, then answer for a voice assistant that will read your reply aloud: "
              "plain sentences, no markdown, no lists, under 150 words unless it truly needs more. "
              "Don't use tools or files.\n\nQuestion: {q}")

_draft = None  # (project, folder, task, continue, turn made in, time made)
_running = {}  # project -> start time
_think = None  # turn the waiting think-hard question was asked in (this run only)
_last = None   # (project, finished ok, time.time()) of the last finished job


def _env():
    """His environment without ANTHROPIC_API_KEY, so Claude Code uses his
    subscription login instead of billing the API key."""
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    return env


def _apps_path():
    return os.path.join(config.MEMORY_DIR, "claude_code_apps.json")


def _load_apps():
    """Apps Claude Code built before, so he can ask for changes later."""
    try:
        with open(_apps_path(), encoding="utf-8") as f:
            apps = json.load(f)
    except (OSError, ValueError):
        return
    for name, path in (apps.items() if isinstance(apps, dict) else []):
        if isinstance(path, str) and os.path.isdir(path):
            PROJECTS.setdefault(name, path)


def _remember_app(name, path):
    try:
        with open(_apps_path(), encoding="utf-8") as f:
            apps = json.load(f)
    except (OSError, ValueError):
        apps = {}
    apps[name] = path
    os.makedirs(os.path.dirname(_apps_path()), exist_ok=True)
    with open(_apps_path(), "w", encoding="utf-8") as f:
        json.dump(apps, f, indent=1)
    PROJECTS[name] = path


def _open_app(folder):
    """Open what was built: index.html in the browser, else the folder."""
    for name in ("index.html", "main.py"):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            break
    else:
        path = folder
    try:
        if hasattr(os, "startfile"):
            os.startfile(path)
        elif path.endswith(".html"):
            import webbrowser
            webbrowser.open("file://" + path)
        return os.path.basename(path)
    except OSError as e:
        print(f"[claude code] couldn't open {path}: {e}")
        return None


def _folder(project):
    name = (project or "").strip().lower()
    for key, path in PROJECTS.items():
        if key.lower() == name:
            return key, path
    if len(PROJECTS) == 1 and not name:
        return next(iter(PROJECTS.items()))
    return None, None


def _summary(text, sentences=2):
    parts = text.replace("\n", " ").split(". ")
    return ". ".join(parts[:sentences]).strip()[:400]


def _run(project, folder, task, cont, new_app=False):
    global _last
    exe = shutil.which("claude") or "claude"
    cmd = [exe, "-p", task, "--output-format", "json", "--permission-mode", PERMISSION_MODE]
    if cont:
        cmd.append("--continue")
    t0 = time.monotonic()
    try:
        out = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, encoding="utf-8",
                             timeout=TIMEOUT_MINUTES * 60, env=_env())
        try:
            data = json.loads(out.stdout)
            result = data.get("result") or out.stderr or "It finished without a reply."
            failed = data.get("is_error", False)
        except ValueError:
            result, failed = (out.stdout or out.stderr or "No output.").strip(), out.returncode != 0
    except subprocess.TimeoutExpired:
        result, failed = f"It was still going after {TIMEOUT_MINUTES} minutes, so I stopped it.", True
    except Exception as e:
        result, failed = f"Couldn't run Claude Code: {e}", True
    finally:
        _running.pop(project, None)
    _last = (project, not failed, time.time())
    minutes = (time.monotonic() - t0) / 60
    print(f"[claude code] {project} finished in {minutes:.1f} min: {result[:200]}")
    sent = False
    try:
        import telegram_bot
        sent = telegram_bot.notify(f"Claude Code ({project}): {task}\n\n{result}")
    except Exception as e:
        print(f"[claude code] couldn't send to Telegram: {e}")
    head = "Sir, Claude Code ran into trouble" if failed else "Sir, Claude Code has finished"
    opened = None
    if new_app and not failed:
        _remember_app(project, folder)
        opened = _open_app(folder)
    timers.announce(f"{head} on {project}. {_summary(result)}"
                    + (" I've opened it for you." if opened else "")
                    + (" The full reply is on your phone." if sent else ""))


_load_apps()


def draft_waiting() -> bool:
    """A Claude Code job was read back in an earlier turn and is waiting for his yes."""
    return (_draft is not None and skills.turn > _draft[4]
            and time.monotonic() - _draft[5] <= DRAFT_MINUTES * 60)


def drop_draft():
    global _draft
    _draft = None


def plan_task(a):
    global _draft
    if not shutil.which("claude"):
        return INSTALL
    project, folder = _folder(a.get("project"))
    if not folder:
        name = (a.get("project") or "").strip()
        if name and a.get("task"):
            # A project he doesn't have yet ("make a new folder"): a new app in Documents/Jarvis apps.
            # Asking "which project?" again looped forever on the hub.
            return plan_app({"what": a["task"], "name": name})
        if not PROJECTS:
            return "Say what to build, and I'll make a new folder for it in Documents/" + APPS_FOLDER + "."
        return (f"Which project? Known ones: {', '.join(PROJECTS)}, or give a new name and I'll make a new "
                f"folder for it in Documents/{APPS_FOLDER}.")
    if not os.path.isdir(folder):
        return f"The folder for {project} doesn't exist: {folder}"
    task = (a.get("task") or "").strip()
    if not task:
        return "No task given."
    _draft = (project, folder, task, bool(a.get("continue_last")), skills.turn, time.monotonic(), False)
    drop_think()   # the newest thing he was asked about is what his yes means
    return (f"Ready to ask Claude Code, in {project}: \"{task}\". Read the task back to him in a few "
            "words and ask whether to start. Only call start_claude_code_task after he says yes.")


def plan_app(a):
    """A new small app or web page, built by Claude Code in its own folder."""
    global _draft
    if not shutil.which("claude"):
        return INSTALL
    what = (a.get("what") or "").strip()
    if not what:
        return "Say what the app should do."
    from skills import files
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", a.get("name") or what)
    name = re.sub(r"\s+", " ", name).strip()[:40] or "app"
    taken = next((k for k in PROJECTS if k.lower() == name.lower()), None)
    if taken:
        return (f"There's already an app called {taken}. To change it use plan_claude_code_task with "
                f"project \"{taken}\", or pick another name.")
    folder = files._unique(os.path.join(files._folder("documents") or os.path.expanduser("~"), APPS_FOLDER, name))
    task = APP_TASK.format(what=what + (f". {a['details']}" if a.get("details") else ""))
    _draft = (name, folder, task, False, skills.turn, time.monotonic(), True)
    drop_think()
    return (f"Ready to have Claude Code build \"{name}\" ({what}) in Documents/{APPS_FOLDER}. It takes a few "
            "minutes and uses his Claude plan. Read that back in a few words and ask whether to start. Only call "
            "start_claude_code_task after he says yes.")


def start_task(a):
    global _draft
    if _draft is None:
        return "There's no task waiting. Use plan_claude_code_task first."
    project, folder, task, cont, made_in, made_at, new_app = _draft
    if skills.turn <= made_in:
        return "Wait for him to say yes first: read the task back and ask."
    if time.monotonic() - made_at > DRAFT_MINUTES * 60:
        _draft = None
        return "That task was planned too long ago; plan it again."
    if project in _running:
        return f"Claude Code is already working on {project}."
    _draft = None
    if new_app:
        os.makedirs(folder, exist_ok=True)
    _running[project] = time.monotonic()
    threading.Thread(target=_run, args=(project, folder, task, cont, new_app), daemon=True).start()
    return f"Started Claude Code on {project}. Tell him you'll let him know when it's done."


def _ask_think(question):
    exe = shutil.which("claude") or "claude"
    cmd = [exe, "-p", THINK_TASK.format(q=question), "--output-format", "json",
           "--permission-mode", "default", "--max-turns", "3"]
    if THINK_MODEL:
        cmd += ["--model", THINK_MODEL]
    folder = os.path.join(config.MEMORY_DIR, "think")   # empty: no repo or CLAUDE.md to wander into
    os.makedirs(folder, exist_ok=True)
    try:
        out = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, encoding="utf-8",
                             timeout=THINK_TIMEOUT, env=_env())
    except subprocess.TimeoutExpired:
        return None, f"Claude took over {THINK_TIMEOUT} seconds, so I stopped it."
    except Exception as e:
        return None, f"Couldn't run Claude Code: {e}"
    try:
        data = json.loads(out.stdout)
        if data.get("is_error"):
            return None, str(data.get("result") or "Claude Code returned an error.")[:300]
        return (data.get("result") or "").strip() or None, "It gave no answer."
    except ValueError:
        text = (out.stdout or "").strip()
        if out.returncode == 0 and text:
            return text, ""
        return None, (out.stderr or text or "No output.").strip()[:300]


def _think_path():
    return os.path.join(config.MEMORY_DIR, "think_pending.json")


def _pending():
    """The think-hard question waiting for his yes (kept on disk, so an update
    or restart between the question and his yes doesn't lose it)."""
    try:
        with open(_think_path(), encoding="utf-8") as f:
            p = json.load(f)
        if isinstance(p, dict) and p.get("q") and time.time() - float(p.get("at", 0)) < DRAFT_MINUTES * 60:
            return p
    except (OSError, ValueError, TypeError):
        pass
    return None


def _set_pending(question):
    global _think
    _think = skills.turn if question else None
    try:
        if question:
            os.makedirs(config.MEMORY_DIR, exist_ok=True)
            with open(_think_path(), "w", encoding="utf-8") as f:
                json.dump({"q": question, "at": time.time()}, f)
        elif os.path.exists(_think_path()):
            os.remove(_think_path())
    except OSError as e:
        print(f"[think hard] couldn't save the waiting question: {e}")


def think_waiting() -> bool:
    """A think-hard question is waiting for his yes."""
    return _pending() is not None


def drop_think():
    _set_pending(None)


def think_hard(a):
    """A hard question for Claude (his subscription, through Claude Code). Asks
    first; his yes is caught in code (skills.route passes confirmed=True) and
    runs the question he was asked about, whatever the model rewrites."""
    if not shutil.which("claude"):
        return INSTALL
    from brain import paid
    pending = _pending()
    if a.get("confirmed"):
        if not pending:
            return "There's no think-hard question waiting; ask him what to think about."
        question = pending["q"]
    else:
        question = (a.get("question") or "").strip()
        if not question:
            return "Say what to think hard about."
        if skills.BUILD.search(question) or skills._APPS.search(question):
            return ("That's something to build, and think_hard can only reply, not write files. Use plan_new_app "
                    "for a new app (or plan_claude_code_task to change one); Claude Code builds it on his PC.")
        if paid.ask_first():
            if pending and _think == skills.turn:
                return "You already asked him this turn. Don't call think_hard again; wait for his answer."
            _set_pending(question)
            drop_draft()   # a newer question replaces a waiting app build
            return ("Not sent yet. Ask him in one short sentence whether to think hard on this with Claude "
                    "(it uses his Claude plan, takes up to a minute). His yes is handled for you: don't call "
                    "think_hard again this turn.")
    _set_pending(None)
    print(f"[think hard] {question[:120]}")
    answer, why = _ask_think(question)
    if not answer:
        return f"Thinking hard failed: {why} Tell him briefly, then give your own best answer."
    return THINK_DONE + " " + answer


def status(a):
    """The real state of his Claude Code jobs. The model once made up progress ("the skeleton's in
    place, UI wired") for an app that was never started."""
    out = [f"{p}: Claude Code is still working on it ({(time.monotonic() - t) / 60:.0f} min so far; "
           "no progress details until it finishes)" for p, t in _running.items()]
    if _draft is not None and time.monotonic() - _draft[5] <= DRAFT_MINUTES * 60:
        out.append(f"{_draft[0]}: planned but NOT started, waiting for his yes")
    if _last:
        p, ok, at = _last
        ago = (time.time() - at) / 60
        out.append(f"last finished job: {p}, {'done' if ok else 'failed'} {ago:.0f} min ago")
    if not out:
        return ("Claude Code isn't working on anything and nothing was started. Tell him that plainly "
                "(don't make up progress) and offer to start it now.")
    return "; ".join(out) + ". Tell him only this; don't add progress details."


SKILLS = [
    {
        "name": "think_hard",
        "description": (
            "Send a HARD question to Claude, a much stronger brain, through Claude Code on his PC (uses his Claude "
            "plan). Use when he says 'think hard', 'think about this properly', 'ask Claude', or for tough maths, "
            "proofs, tricky planning or deep explanations the free models get wrong. It can only REPLY: never use it "
            "to build or change an app or code (use plan_new_app / plan_claude_code_task). Asks him first; his yes "
            "is handled for you."
        ),
        "parameters": {
            "type": "object",
            "properties": {"question": {"type": "string", "description": "the full question with any context he gave"}},
        },
        "run": think_hard,
    },
    {
        "name": "plan_claude_code_task",
        "description": (
            "Prepare a coding job for Claude Code (an AI coding agent) in one of his project folders, "
            "e.g. 'ask Claude Code to fix the timer bug in Hikari'. A project name he doesn't have yet makes a "
            "new folder for it (same as plan_new_app). Step 1 of 2: this only prepares it."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "project": {"type": "string", "description": "project name, e.g. 'jarvis'"},
                "task": {"type": "string", "description": "the instruction for Claude Code, in full sentences"},
                "continue_last": {"type": "boolean", "description": "carry on from the last Claude Code session there"},
            },
            "required": ["task"],
        },
        "run": plan_task,
    },
    {
        "name": "plan_new_app",
        "description": (
            "Have Claude Code build a NEW small app, tool, game or web page for him ('build me a pomodoro "
            "timer', 'make a web page for my study schedule', 'a little app to track my marks'). Step 1 of 2: "
            "this only prepares it; start_claude_code_task starts it after he says yes. To change an app "
            "built before, use plan_claude_code_task with its name as project."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "what": {"type": "string", "description": "what it should do, in his words"},
                "details": {"type": "string", "description": "looks, features, Python vs web page"},
                "name": {"type": "string", "description": "short name, e.g. 'pomodoro'"},
            },
            "required": ["what"],
        },
        "run": plan_app,
    },
    {
        "name": "start_claude_code_task",
        "description": "Step 2 of 2: start the prepared Claude Code job, only after he said yes in his latest message.",
        "parameters": {"type": "object", "properties": {}},
        "run": start_task,
    },
    {
        "name": "claude_code_status",
        "description": "Real state of Claude Code builds: running, waiting or finished. Never invent progress.",
        "parameters": {"type": "object", "properties": {}},
        "run": status,
    },
]
