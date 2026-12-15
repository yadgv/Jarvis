"""Screen time on the PC: which apps and sites he actually spends his time on.

    "How long was I on YouTube today?" / "What's my screen time this week?"
    "Limit YouTube to an hour a day" (a spoken heads-up once he passes it, never a block)
    "Next time I open Discord, remind me to message Sam" (said when that app/site comes to the front)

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


def remind_on_open(a):
    app = str(a.get("app") or "").strip()
    text = str(a.get("text") or "").strip()
    if not app or not text:
        return "Which app or site, and what should I remind him of?"
    name = label(app, app) or app
    global _dirty
    with _lock:
        _get().setdefault("on_open", []).append({"app": name, "text": text[:200]})
        _dirty = True
    _flush()
    return f"Done. Next time {name} is in front, I'll remind you: {text}."


def opened(name):
    """Reminders waiting for `name` (removed once returned)."""
    global _dirty
    if not name:
        return []
    with _lock:
        waiting = _get().get("on_open") or []
        due = [r for r in waiting if r["app"].lower() == name.lower()]
        if due:
            _get()["on_open"] = [r for r in waiting if r not in due]
            _dirty = True
    return [r["text"] for r in due]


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
                from skills import timers
                line = add(name, SAMPLE_EVERY)
                if line:
                    timers.announce(line)
                notes = opened(name)
                if notes:
                    timers.announce(f"Sir, you opened {name}. You asked me to remind you: " + "; ".join(notes) + ".")
                    _flush()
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
    {"name": "remind_on_open",
     "description": ("Reminder tied to an app or site instead of a time: 'next time I open Discord, remind me to "
                     "message Sam', 'when I'm on Canvas remind me to check the quiz'. Said when it comes to the front."),
     "parameters": {"type": "object", "properties": {
         "app": {"type": "string"}, "text": {"type": "string", "description": "what to remind him"}},
         "required": ["app", "text"]},
     "run": remind_on_open},
    {"name": "screen_limit",
     "description": ("Daily screen-time limit for an app or site: a spoken heads-up once he passes it (never "
                     "blocks). minutes 0 removes it; no app lists the limits."),
     "parameters": {"type": "object", "properties": {
         "app": {"type": "string"}, "minutes": {"type": "number"}}},
     "run": screen_limit},
]
