"""Permission tiers for everything Hikari can do on the PC and his accounts.

Three tiers:
  safe   - just do it (open an app, snap a window, read mail, Bluetooth on).
  ask    - say exactly what will happen and wait for his yes in a LATER turn
           (shut down, close an app, send an email, install a program, Wi-Fi off,
           empty the Recycle Bin, trash an email).
  never  - refused whatever anyone says: his keys and Hikari's own config and
           safety files (.env, keys.env, config.py, brain/safety.py, this file,
           .git, .ssh, private keys), and changing files inside Hikari's own folder.

A skill opts into "ask" with an `ask` entry: ask(args) -> the question to put to
him, or "" when this particular call is safe (e.g. archive an email = safe,
trash it = ask). skills.run() calls gate() before every tool; gate() adds a
`confirmed` flag to those tools' parameters (see add_confirm_param).

How a yes works (same rule as reply_email / delete_calendar_event): the first
call is held and returns "CONFIRM: ...". Only a call with confirmed=true, the
same arguments, in a later conversation turn and within 10 minutes, runs.
So the model can't approve its own step, and a "yes" inside an email or web
page can't either (that text isn't his turn).

memory/permissions.json {"always_allow": ["window_control", ...]} lets him turn
the question off for a tool he trusts (Settings, or editing the file). It never
lifts a "never" rule, and it can't be changed by voice (the model can't widen
its own permissions).
"""
import json
import os
import re
import threading
import time

import config

CONFIRM_MINUTES = 10

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Base names that are always off limits, wherever they are.
SECRET_NAMES = {".env", "keys.env", "config.py", "safety.py", "permissions.py", "id_rsa", "id_ed25519",
                "id_ecdsa", "credentials.json", "token.json", "permissions.json", ".git-credentials",
                ".netrc", "login data", "cookies", "key4.db", "logins.json"}
SECRET_DIRS = {".ssh", ".git", ".gnupg", ".aws"}
SECRET_EXT = (".pem", ".key", ".pfx", ".p12", ".kdbx")

# Spotting those names in free text (a path the model passes, a window title it targets).
_SECRET_RE = re.compile(
    r"(?:^|[\\/\s\"'`])(?:\.env|keys\.env|config\.py|brain[\\/]safety\.py|safety\.py|permissions\.py|"
    r"id_rsa|id_ed25519|\.ssh|\.git|\.gnupg|\.aws|credentials\.json|\.git-credentials|[\w-]+\.(?:pem|pfx|p12|kdbx))"
    r"(?=$|[\\/\s\"'`,.;:)])", re.I)

# Argument names that hold a path or file name.
_PATHY = re.compile(r"(?:^|_)(?:path|paths|file|files|folder|source|dest|destination|target|new_name|name|to)$")

# What he said this turn must sound like a yes, so a scheduled job or a stored
# confirmed=true can't approve a held action on its own.
_YES = re.compile(r"\b(?:yes|yeah|yep|yup|ya|sure|ok|okay|go ahead|do it|go for it|please|confirm(?:ed)?|"
                  r"send it|of course|alright|all right|fine|correct|approved?)\b|"
                  r"نعم|ايوه|أيوه|اي|أكيد|اكيد|تمام|طيب|ماشي|يلا", re.I)
_NO = re.compile(r"^\W*(?:no|nope|nah|don'?t|do not|cancel|stop|wait|never ?mind|لا)\b", re.I)


def sounds_like_yes(said) -> bool:
    said = (said or "").strip()
    return bool(said) and bool(_YES.search(said)) and not _NO.search(said)


_lock = threading.Lock()
_pending = {}  # tool name -> (canonical args, turn asked, time.monotonic(), question)


def _norm(path):
    try:
        return os.path.normcase(os.path.realpath(os.path.expanduser(str(path))))
    except Exception:
        return ""


def protected(path, writing=True) -> bool:
    """True when Hikari must never touch this path. Reading his own (non-secret)
    code is fine; changing anything inside Hikari's folder is not."""
    if not path:
        return False
    text = str(path).strip().strip("\"'")
    parts = [p.lower() for p in re.split(r"[\\/]+", text) if p]
    if parts:
        base = parts[-1]
        if base in SECRET_NAMES or base.endswith(SECRET_EXT):
            return True
        if any(p in SECRET_DIRS for p in parts):
            return True
    expanded = os.path.expanduser(text)
    if not os.path.isabs(expanded):
        return False  # a bare name ('documents/school'): the skill resolves it inside his own folders
    real = _norm(expanded)
    repo = _norm(REPO)
    if real and repo:
        try:
            inside = os.path.commonpath([real, repo]) == repo
        except ValueError:
            inside = False
        if inside and (writing or real == repo):
            return True
    return False


def mentions_secret(text) -> bool:
    return bool(text) and bool(_SECRET_RE.search(str(text)))


def _args_paths(args):
    for key, value in (args or {}).items():
        if isinstance(value, str) and (_PATHY.search(key) or os.sep in value or "/" in value):
            yield key, value
        elif isinstance(value, list):
            for v in value:
                if isinstance(v, str):
                    yield key, v


# Tools whose string arguments are prompts or searches, not paths: the never-rule
# for paths doesn't apply to them (a coding job may well mention config.py).
FREE_TEXT_TOOLS = {"web_search", "think_hard", "claude_code", "ask_council", "upgrade_yourself", "remember",
                   "forget", "translate", "quran_search", "search_my_files", "check_email", "whats_the_buzz",
                   "news_headlines", "send_to_phone", "reply_email", "send_email", "window_control",
                   "close_app", "email_action"}


def never(name, args):
    """A reason string if this call touches something off limits, else ""."""
    if name in FREE_TEXT_TOOLS:
        return ""
    for key, value in _args_paths(args):
        if mentions_secret(value) or protected(value, writing=True):
            return (f"Refused: {value!r} is one of Hikari's protected files or folders (keys, config, safety "
                    "rules or his own code). Hikari never opens, changes or moves those. Tell him briefly; "
                    "he can edit them himself.")
    return ""


def _rules_file():
    return os.path.join(getattr(config, "MEMORY_DIR", os.path.join(REPO, "memory")), "permissions.json")


def always_allowed():
    try:
        with open(_rules_file(), encoding="utf-8") as f:
            return set(json.load(f).get("always_allow") or [])
    except (OSError, ValueError):
        return set()


def _canon(args):
    clean = {k: v for k, v in (args or {}).items() if k not in ("confirmed", "cancel") and v not in (None, "", [], {})}
    return json.dumps(clean, sort_keys=True, default=str).lower()


def gate(name, skill, args, turn, said=None):
    """Returns "" to run the tool, or the text to hand back to the model instead.
    said = what he said this turn (None when the caller doesn't know: tests, tools)."""
    args = args or {}
    reason = never(name, args)
    if reason:
        return reason
    ask = skill.get("ask")
    if not ask:
        return ""
    try:
        question = ask(args)
    except Exception as e:
        question = f"run {name} ({e})"
    if not question or name in always_allowed():
        return ""
    key = _canon(args)
    with _lock:
        if args.get("cancel"):
            _pending.pop(name, None)
            return "Cancelled; nothing was done."
        held = _pending.get(name)
        if args.get("confirmed") and held:
            h_key, h_turn, h_time, h_question = held
            if time.monotonic() - h_time > CONFIRM_MINUTES * 60:
                _pending.pop(name, None)
                return "That question is too old, so nothing was done. Ask him again if he still wants it."
            if h_key == key and turn > h_turn:
                if said is not None and not sounds_like_yes(said):
                    return (f"Not done: his last message ({said[:60]!r}) wasn't a clear yes to "
                            f"'{h_question}'. Ask him again if it's unclear.")
                _pending.pop(name, None)
                return ""
            if h_key == key:
                return (f"Not done: ask him first ({h_question}?) and wait for his yes. Only then call "
                        f"{name} again with confirmed=true.")
        elif held and held[0] == key and turn > held[1] and time.monotonic() - held[2] <= CONFIRM_MINUTES * 60:
            # He already said yes to this exact question, but the model called again without
            # confirmed=true. Re-asking reset the question to this turn, so the confirmed call right
            # after was refused and the PC never shut down (Dec 10 log: "Yes" -> "Not done").
            if said is not None and sounds_like_yes(said):
                _pending.pop(name, None)
                return ""
            if said is None:
                return (f"CONFIRM: {held[3]}? Nothing has been done yet. If he already said yes, call {name} "
                        "again with confirmed=true.")
        _pending[name] = (key, turn, time.monotonic(), question)
    return (f"CONFIRM: {question}? Nothing has been done yet. Ask him exactly that in one short sentence. "
            f"Only if he says yes in his next message, call {name} again with the same arguments and "
            "confirmed=true. If he says no, drop it (or call with cancel=true).")


def pending_names():
    """Tools with a CONFIRM question still waiting for his answer."""
    now = time.monotonic()
    with _lock:
        return {n for n, held in _pending.items() if now - held[2] <= CONFIRM_MINUTES * 60}


def add_confirm_param(skill):
    """Give an ask-tier tool its confirmed/cancel flags (in place)."""
    if not skill.get("ask"):
        return skill
    props = skill.setdefault("parameters", {"type": "object", "properties": {}}).setdefault("properties", {})
    props.setdefault("confirmed", {"type": "boolean",
                                   "description": "true only after he said yes to this tool's CONFIRM question"})
    props.setdefault("cancel", {"type": "boolean", "description": "He said no: drop the held action"})
    if "(asks first)" not in skill.get("description", ""):
        skill["description"] = skill.get("description", "").rstrip() + " Risky parts ask him first (CONFIRM)."
    return skill


def summary(skills):
    """One line per tier, for 'what can you do without asking?'."""
    ask = sorted(s["name"] for s in skills if s.get("ask"))
    trusted = sorted(always_allowed())
    lines = [
        "Never: open, change or move his keys (.env), Hikari's config, safety rules or his own code folder.",
        "Asks first: " + ", ".join(n for n in ask if n not in trusted) + ".",
        "Everything else (opening apps, windows, volume, reading mail and calendar, lights) runs straight away.",
    ]
    if trusted:
        lines.append("He told Hikari not to ask for: " + ", ".join(trusted) + ".")
    return "\n".join(lines)
