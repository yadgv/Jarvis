"""Screen time on the PC: which apps and sites he actually spends his time on.

    "How long was I on YouTube today?" / "What's my screen time this week?"
    "Limit YouTube to an hour a day" (a spoken heads-up once he passes it, never a block)
    "Next time I open Discord, remind me to message Sam" (said when that app/site comes to the front)
    "Every time I open Steam, ask if my homework's done" (repeats); "what app reminders do I have?"
    Focus mode (skills/modes.py) counts what he used during the session, nudges him when a
    distracting app (Discord, Steam...) or one past its daily limit comes up, and passing a limit
    offers a focus session.

Every SAMPLE_EVERY seconds the window in front is counted, unless he's been away
from the keyboard and mouse for SCREEN_TIME_IDLE_MIN. Only a short label is kept
(a known site like "YouTube" from the title, otherwise the app's name), never the
window title itself. Totals per day go to memory/screen_time.json (last 30 days).
"""
import os
import sys
import threading
import time
from datetime import datetime, timedelta

import config
from brain import memory

FILE = "screen_time.json"
SAMPLE_EVERY = 30      # seconds between looks at the window in front
SAVE_EVERY = 300       # seconds between writes to disk
KEEP_DAYS = 30
# Sites named in the browser title win over the browser's own name.
SITES = ["YouTube", "Netflix", "Twitch", "Instagram", "TikTok", "Reddit", "Facebook", "Twitter", "Discord",
         "Canvas", "ChatGPT", "Claude", "Gmail", "Google Docs", "Google Drive", "Wikipedia", "Amazon",
         "Spotify", "WhatsApp", "Snapchat", "Khan Academy", "Quizlet", "Desmos", "GitHub", "Stack Overflow"]
APP_NAMES = {"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "brave": "Brave", "opera": "Opera",
             "code": "VS Code", "explorer": "File Explorer", "winword": "Word", "excel": "Excel",
             "powerpnt": "PowerPoint", "onenote": "OneNote", "outlook": "Outlook", "teams": "Teams",
             "ms-teams": "Teams", "steam": "Steam", "discord": "Discord", "spotify": "Spotify",
             "applemusic": "Apple Music", "itunes": "Apple Music", "windowsterminal": "Terminal", "cmd": "Terminal",
             "powershell": "Terminal", "notepad": "Notepad", "acrobat": "Acrobat", "acrord32": "Acrobat",
             "obsidian": "Obsidian", "blender": "Blender", "fusion360": "Fusion 360", "openscad": "OpenSCAD",
             "minecraft": "Minecraft", "javaw": "Minecraft", "robloxplayerbeta": "Roblox"}
SKIP = {"", "lockapp", "searchhost", "shellexperiencehost", "startmenuexperiencehost", "applicationframehost",
        "python", "python3", "pythonw", "python3.13"}

_lock = threading.Lock()
_started = False
_dirty = False


def label(title, app):
    """'YouTube' for a YouTube tab, else the app's friendly name ('VS Code'), '' to skip."""
    t = (title or "").lower()
    if "hikari" in t or "jarvis" in t:
        return ""
    for s in SITES:
        if s.lower() in t:
            return s
    a = os.path.splitext(os.path.basename(app or ""))[0].lower()
    if a in SKIP:
        return ""
    return APP_NAMES.get(a, a[:1].upper() + a[1:])


def _data():
    d = memory._read(FILE, {})
    if not isinstance(d, dict):
        d = {}
    d.setdefault("days", {})
    d.setdefault("limits", {})
    d.setdefault("warned", {})
    return d


_cache = None
_session = None        # {label: seconds} while a focus session runs (skills/modes.py)
_front = {"name": ""}  # what was in front at the last look, so app reminders fire on opening it
_nudged = {}           # label -> time of the last "that's not focus work" nudge
FOCUS_NUDGE_EVERY = 300
# Desktop apps that pull him away during focus mode (sites are closed by skills/modes.py).
FOCUS_APPS = ["Discord", "Steam", "Roblox", "Minecraft", "Netflix", "WhatsApp", "Instagram", "TikTok",
              "Snapchat", "Twitch", "Epic Games"]


def _get():
    global _cache
    if _cache is None:
        _cache = _data()
    return _cache


def _flush():
    global _dirty
    with _lock:
        if not _dirty or _cache is None:
            return
        cutoff = (datetime.now().date() - timedelta(days=KEEP_DAYS)).isoformat()
        for k in [k for k in _cache["days"] if k < cutoff]:
            del _cache["days"][k]
        _cache["warned"] = {k: v for k, v in _cache["warned"].items() if k >= cutoff}
        memory._write(FILE, _cache)
        _dirty = False


def add(name, seconds, now=None):
    """Count `seconds` on `name` for today; returns a limit heads-up line the first time he passes one."""
    global _dirty
    if not name:
        return ""
    now = now or datetime.now()
    day = now.date().isoformat()
    with _lock:
        d = _get()
        today = d["days"].setdefault(day, {})
        today[name] = today.get(name, 0) + seconds
        if _session is not None:
            _session[name] = _session.get(name, 0) + seconds
        _dirty = True
        limit = d["limits"].get(name.lower())
        warned = d["warned"].setdefault(day, [])
        if limit and today[name] >= limit and name.lower() not in warned:
            warned.append(name.lower())
            return f"Sir, that's {nice(today[name])} of {name} today, past your {nice(limit)} limit."
    return ""


def nice(sec):
    m = int(round(sec / 60))
    if m < 60:
        return f"{max(m, 1)} minute" + ("s" if m != 1 else "")
    h, m = divmod(m, 60)
    return f"{h} hour" + ("s" if h != 1 else "") + (f" {m} min" if m else "")


def totals(period="today", now=None):
    """{label: seconds} for today, yesterday or the last 7 days ('week')."""
    now = now or datetime.now()
    today = now.date()
    if period == "yesterday":
        days = [today - timedelta(days=1)]
    elif period == "week":
        days = [today - timedelta(days=i) for i in range(7)]
    else:
        days = [today]
    out = {}
    with _lock:
        d = _get()
        for day in days:
            for k, v in d["days"].get(day.isoformat(), {}).items():
                out[k] = out.get(k, 0) + v
    return out


def _find(name, names):
    n = (name or "").lower().strip()
    for k in names:
        if k.lower() == n:
            return k
    for k in names:
        if n and (n in k.lower() or k.lower() in n):
            return k
    return ""


def _period(text):
    t = (text or "").lower()
    if "yesterday" in t:
        return "yesterday"
    if "week" in t or "7 days" in t:
        return "week"
    return "today"


def screen_time(a=None):
    a = a or {}
    if sys.platform != "win32" and not totals("week"):
        return "Screen time only runs on the Windows PC."
    period = _period(a.get("period"))
    when = {"today": "today", "yesterday": "yesterday", "week": "in the last 7 days"}[period]
    t = totals(period)
    if not t:
        return f"No screen time counted {when} yet."
    app = a.get("app")
    if app:
        k = _find(app, t)
        if not k:
            return f"No time on {app} {when}."
        return f"{nice(t[k])} on {k} {when}."
    total = sum(t.values())
    top = sorted(t.items(), key=lambda kv: -kv[1])[:5]
    return (f"Screen time {when}: {nice(total)} in all. Most: " +
            ", ".join(f"{k} {nice(v)}" for k, v in top) + ".")


def screen_limit(a):
    app = str(a.get("app") or "").strip()
    if not app:
        lim = _get()["limits"]
        if not lim:
            return "No daily limits set."
        return "Daily limits: " + ", ".join(f"{k} {nice(v)}" for k, v in lim.items()) + "."
    name = label(app, app) or app
    minutes = float(a.get("minutes") or 0)
    global _dirty
    with _lock:
        lim = _get()["limits"]
        if minutes <= 0:
            lim.pop(name.lower(), None)
            msg = f"No more limit on {name}."
        else:
            lim[name.lower()] = minutes * 60
            msg = f"Done. I'll tell you once you pass {nice(minutes * 60)} of {name} a day. I won't block it."
        _dirty = True
    _flush()
    return msg


def _same_app(want, name):
    """'discord' matches 'Discord'; 'google docs' matches 'Google Docs'; 'docs' matches it too."""
    w, n = (want or "").lower().strip(), (name or "").lower().strip()
    if not w or not n:
        return False
    return w == n or (len(w) >= 4 and (w in n or n in w))


def app_reminder(a):
    app = str(a.get("app") or "").strip()
    text = str(a.get("text") or "").strip()
    if not app or not text:
        return "Which app or site, and what should I remind him of?"
    name = label(app, app) or app
    every = bool(a.get("every"))
    days = float(a.get("days") or 0)
    item = {"app": name, "text": text[:200], "set": time.time()}
    if every:
        item["every"] = True
    if days > 0:
        item["until"] = time.time() + days * 86400
    global _dirty
    with _lock:
        waiting = _get().setdefault("on_open", [])
        if any(_same_app(r["app"], name) and r["text"].lower() == item["text"].lower() for r in waiting):
            return f"That one's already set for {name}."
        waiting.append(item)
        _dirty = True
    _flush()
    now_open = _same_app(name, _front["name"])
    when = "Every time" if every else "Next time"
    return (f"Done. {when} you open {name}, I'll remind you: {text}." +
            (" (It's open now, so from the next time you switch to it.)" if now_open else "") +
            (f" Until {datetime.fromtimestamp(item['until']).strftime('%A')}." if days > 0 else ""))


def opened(name):
    """Reminders for `name`, just brought to the front (one-off ones removed once returned, old ones dropped)."""
    global _dirty
    if not name:
        return []
    now = time.time()
    with _lock:
        waiting = _get().get("on_open") or []
        keep = [r for r in waiting if r.get("until", now + 1) > now]
        due = [r for r in keep if _same_app(r["app"], name)]
        keep = [r for r in keep if r not in due or r.get("every")]
        if due or len(keep) != len(waiting):
            _get()["on_open"] = keep
            _dirty = True
    return [r["text"] for r in due]


def list_app_reminders(a=None):
    """List, or cancel (cancel = an app name, or 'all'), the notes tied to opening an app or site."""
    a = a or {}
    cancel = str(a.get("cancel") or "").strip()
    global _dirty
    with _lock:
        waiting = _get().get("on_open") or []
        if cancel:
            gone = waiting if cancel.lower() == "all" else [r for r in waiting if _same_app(cancel, r["app"]) or
                                                             cancel.lower() in r["text"].lower()]
            _get()["on_open"] = [r for r in waiting if r not in gone]
            _dirty = bool(gone) or _dirty
    if cancel:
        _flush()
        return f"Cancelled {len(gone)} of them." if gone else f"There's nothing set for {cancel}."
    if not waiting:
        return "No app reminders set."
    return "App reminders: " + "; ".join(
        f"{r['app']}{' (every time)' if r.get('every') else ''}: {r['text']}" for r in waiting) + "."


# ----- focus sessions (skills/modes.py) -----
def session_begin():
    global _session
    with _lock:
        _session = {}


def session_end():
    """{label: seconds} counted since session_begin(), and stop counting."""
    global _session
    with _lock:
        out, _session = dict(_session or {}), None
    return out


def session_line(spent, distracting=()):
    """'Mostly VS Code (30 minutes) and Word (10 minutes); 4 minutes on YouTube.'"""
    if not spent:
        return ""
    bad = {k for k in spent if any(_same_app(d, k) for d in distracting)}
    good = sorted(((k, v) for k, v in spent.items() if k not in bad and v >= 60), key=lambda kv: -kv[1])[:3]
    off = sum(v for k, v in spent.items() if k in bad)
    out = ("Mostly " + " and ".join(f"{k} ({nice(v)})" for k, v in good)) if good else ""
    if off >= 60:
        names = ", ".join(sorted(bad))
        out += ("; " if out else "") + f"{nice(off)} on {names}"
    return (out + ".") if out else ""


def focus_check(name, now=None):
    """During focus mode, a nudge line when a distracting app (or one past its daily limit) is in front."""
    now = now or time.time()
    try:
        from skills import modes
        if not modes.focus_on():
            return ""
        left = max(1, round((modes._focus["until"] - now) / 60))
    except Exception:  # noqa: BLE001
        return ""
    if not name:
        return ""
    limit = _get()["limits"].get(name.lower())
    over = limit and totals("today").get(name, 0) >= limit
    if not (over or any(_same_app(app, name) for app in FOCUS_APPS)):
        return ""
    if now - _nudged.get(name, 0) < FOCUS_NUDGE_EVERY:
        return ""
    _nudged[name] = now
    why = " You're past today's limit on it, too." if over else ""
    return f"Sir, that's {name}, and you're in focus mode: {left} minutes left.{why} Back to it?"


def week_line():
    """For the weekly review: 'about 31 hours; most: VS Code 9 hours, YouTube 6 hours'."""
    t = totals("week")
    if not t:
        return ""
    top = sorted(t.items(), key=lambda kv: -kv[1])[:3]
    return f"{nice(sum(t.values()))} in front of the PC; most: " + ", ".join(f"{k} {nice(v)}" for k, v in top)


def _sample():
    from skills import study, sticky, windows_control
    if sticky.idle_seconds() > float(getattr(config, "SCREEN_TIME_IDLE_MIN", 5)) * 60:
        return ""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    hwnd = u.GetForegroundWindow()
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return label(study._foreground_title(), windows_control._proc_name(pid.value))


def start():
    global _started
    if _started or sys.platform != "win32" or not getattr(config, "SCREEN_TIME", True):
        return
    _started = True

    def loop():
        last_save = time.time()
        while True:
            time.sleep(SAMPLE_EVERY)
            try:
                name = _sample()
                from skills import modes, timers
                say = getattr(timers.announce, "inner", timers.announce)   # not held back by focus mode
                line = add(name, SAMPLE_EVERY)
                if line:
                    if modes.focus_on():
                        say(line)
                    else:
                        say(line + " Want focus mode for half an hour?")
                        modes.offer_focus(30)
                nudge = focus_check(name)
                if nudge:
                    say(nudge)
                if name and name != _front["name"]:
                    notes = opened(name)
                    if notes:
                        say(f"Sir, you opened {name}. You asked me to remind you: " + "; ".join(notes) + ".")
                        _flush()
                if name:
                    _front["name"] = name
                if time.time() - last_save > SAVE_EVERY:
                    _flush()
                    last_save = time.time()
            except Exception as e:  # noqa: BLE001
                print(f"[screen time] {e}")
    threading.Thread(target=loop, daemon=True, name="screen-time").start()


SKILLS = [
    {"name": "screen_time",
     "description": ("Screen time on the PC: how long he spent on an app or site (YouTube, VS Code, Canvas...) "
                     "today, yesterday or this week, or his top apps."),
     "parameters": {"type": "object", "properties": {
         "app": {"type": "string", "description": "app or site name; leave out for the top apps"},
         "period": {"type": "string", "enum": ["today", "yesterday", "week"]}}},
     "run": screen_time},
    {"name": "app_reminder",
     "description": ("Note tied to an app or site instead of a time, said when that app/site comes to the front: "
                     "'next time I open Discord, ... message Sam', 'when I'm on Canvas, ... check the quiz'."),
     "parameters": {"type": "object", "properties": {
         "app": {"type": "string"}, "text": {"type": "string", "description": "what to remind him"},
         "every": {"type": "boolean", "description": "true for 'every time / whenever I open it' (repeats)"},
         "days": {"type": "number", "description": "only for this many days, if he said ('this week' = 7)"}},
         "required": ["app", "text"]},
     "run": app_reminder},
    {"name": "list_app_reminders",
     "description": ("List the notes tied to opening an app or site, or cancel them (cancel = the app's name, "
                     "or 'all')."),
     "parameters": {"type": "object", "properties": {"cancel": {"type": "string"}}},
     "run": list_app_reminders},
    {"name": "screen_limit",
     "description": ("Daily screen-time limit for an app or site: a spoken heads-up once he passes it (never "
                     "blocks). minutes 0 removes it; no app lists the limits."),
     "parameters": {"type": "object", "properties": {
         "app": {"type": "string"}, "minutes": {"type": "number"}}},
     "run": screen_limit},
]
