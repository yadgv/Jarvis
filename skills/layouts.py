"""Window layouts: save where his windows are, and put them back.

    "Save this layout as study"        "Restore my study layout" / "load the coding layout"
    "List my layouts"                  "Delete the gaming layout"
    "Restore my last session"          "Where was I?" / "what was I working on?"

A layout is each open window's app, title, place and size (memory/layouts.json).
Restoring moves the windows that are open back into place and opens the apps
that aren't (their .exe, as saved), then places those too once they appear.
Every LAYOUT_AUTOSAVE_MIN minutes the open windows are kept as "last session",
so after a restart or a break he can say "restore my last session" or ask
"where was I?". Windows only; Hikari's own windows are never saved.
"""
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime

import config
from brain import memory

IS_WINDOWS = sys.platform == "win32"
FILE = "layouts.json"
LAST = "last session"
# Hikari itself (Python), the shell and the taskbar: never saved or reopened.
SKIP_APPS = {"python.exe", "pythonw.exe", "python3.exe", "python3.13.exe", "py.exe", "shellexperiencehost.exe",
             "searchhost.exe", "startmenuexperiencehost.exe", "textinputhost.exe", "lockapp.exe"}
# Saved and moved, but never reopened by .exe (they need more than the .exe to come back).
NO_LAUNCH = {"explorer.exe", "applicationframehost.exe", "systemsettings.exe"}
_lock = threading.Lock()
_started = False


def _load():
    data = memory._read(FILE, {})
    return data if isinstance(data, dict) else {}


def _save(data):
    with _lock:
        memory._write(FILE, data)


def clean_name(name):
    """'my Study layout' -> 'study'."""
    n = re.sub(r"\b(?:my|the|a|layout|setup|set-up|windows?)\b", " ", (name or "").lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", "", n)).strip()


# ---------- reading and moving windows (Windows) ----------
def snapshot():
    """[{app, exe, title, rect, state}] for his open windows, top one first."""
    if not IS_WINDOWS:
        return []
    import ctypes
    from ctypes import wintypes
    from skills import windows_control
    user32 = ctypes.windll.user32
    out = []
    for w in windows_control._windows():
        app = (w.get("app") or "").lower()
        if not app or app in SKIP_APPS or "hikari" in w["title"].lower():
            continue
        r = wintypes.RECT()
        user32.GetWindowRect(w["hwnd"], ctypes.byref(r))
        state = "min" if w.get("minimized") else ("max" if user32.IsZoomed(w["hwnd"]) else "normal")
        out.append({"app": app, "exe": _exe(w.get("pid")), "title": w["title"][:120],
                    "rect": [r.left, r.top, r.right, r.bottom], "state": state})
    return out


def _exe(pid):
    try:
        import psutil
        return psutil.Process(pid).exe()
    except Exception:
        return ""


def _open_windows():
    from skills import windows_control
    return [w for w in windows_control._windows() if (w.get("app") or "").lower() not in SKIP_APPS]


def _place(hwnd, item):
    import ctypes
    user32 = ctypes.windll.user32
    user32.ShowWindow(hwnd, 9)   # restore first, or a maximised window ignores the move
    left, top, right, bottom = item["rect"]
    if item.get("state") != "min" and right - left > 50 and bottom - top > 50:
        user32.MoveWindow(hwnd, left, top, right - left, bottom - top, True)
    if item.get("state") == "max":
        user32.ShowWindow(hwnd, 3)
    elif item.get("state") == "min":
        user32.ShowWindow(hwnd, 6)


# ---------- matching (pure, tested) ----------
def _words(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def match(saved, open_now):
    """Pair saved windows with open ones: same app, best title overlap, each
    open window used once. Returns (pairs [(saved, open)], missing [saved])."""
    used, pairs, missing = set(), [], []
    for item in saved:
        best, score = None, -1
        for i, w in enumerate(open_now):
            if i in used or (w.get("app") or "").lower() != item["app"]:
                continue
            s = len(_words(item.get("title")) & _words(w.get("title")))
            if s > score:
                best, score = i, s
        if best is None:
            missing.append(item)
        else:
            used.add(best)
            pairs.append((item, open_now[best]))
    return pairs, missing


def describe(windows, limit=8):
    """'Word: Lab report.docx; Chrome: Canvas - Thermo' for speaking."""
    parts = []
    for w in windows[:limit]:
        app = re.sub(r"\.exe$", "", w["app"]).replace("applicationframehost", "app")
        title = w["title"]
        parts.append(title if app.lower() in title.lower() else f"{app}: {title}")
    more = f" and {len(windows) - limit} more" if len(windows) > limit else ""
    return "; ".join(parts) + more


# ---------- actions ----------
def save_layout(name, windows=None):
    name = clean_name(name) or "default"
    windows = snapshot() if windows is None else windows
    if not windows:
        return "There are no open windows to save." if IS_WINDOWS else "Layouts only work on the Windows PC."
    data = _load()
    data[name] = {"saved": datetime.now().isoformat(timespec="minutes"), "windows": windows}
    _save(data)
    return f"Saved the {name} layout: {len(windows)} windows ({describe(windows, 5)})."


def restore_layout(name):
    if not IS_WINDOWS:
        return "Layouts only work on the Windows PC."
    name = clean_name(name) or LAST
    data = _load()
    if name not in data:
        close = [n for n in data if _words(name) & _words(n)]
        if len(close) == 1:
            name = close[0]
        else:
            have = ", ".join(sorted(data)) or "none yet"
            return f"There's no layout called {name}. Saved layouts: {have}."
    saved = data[name]["windows"]
    pairs, missing = match(saved, _open_windows())
    for item, w in pairs:
        try:
            _place(w["hwnd"], item)
        except Exception as e:  # noqa: BLE001
            print(f"[layouts] couldn't move {item['app']}: {e}")
    opened = []
    for item in missing:
        exe = item.get("exe") or ""
        if item["app"] in NO_LAUNCH or not exe or not os.path.exists(exe) or exe.lower() in opened:
            continue
        try:
            subprocess.Popen([exe], close_fds=True)
            opened.append(exe.lower())
        except Exception as e:  # noqa: BLE001
            print(f"[layouts] couldn't open {exe}: {e}")
    if opened:
        threading.Thread(target=_place_late, args=(missing,), daemon=True, name="layout-late").start()
    names = sorted({re.sub(r"\.exe$", "", os.path.basename(e)) for e in opened})
    said = f"Put {len(pairs)} window{'s' if len(pairs) != 1 else ''} back for the {name} layout"
    return said + (f", and opening {', '.join(names)}." if names else ".")


def _place_late(missing, wait=20):
    """Apps just opened take a few seconds to show a window: place them when they do."""
    left, end = list(missing), time.time() + wait
    while left and time.time() < end:
        time.sleep(2)
        pairs, left = match(left, _open_windows())
        for item, w in pairs:
            try:
                _place(w["hwnd"], item)
            except Exception as e:  # noqa: BLE001
                print(f"[layouts] {e}")


def list_layouts():
    data = _load()
    if not data:
        return "No layouts saved yet. Say 'save this layout as study' to make one."
    return "Saved layouts: " + "; ".join(
        f"{n} ({len(v.get('windows', []))} windows, {v.get('saved', '?').replace('T', ' ')})"
        for n, v in sorted(data.items())) + "."


def delete_layout(name):
    name = clean_name(name)
    data = _load()
    if name not in data:
        return f"There's no layout called {name}."
    del data[name]
    _save(data)
    return f"Deleted the {name} layout."


def window_layout(a):
    action = str(a.get("action") or "list").lower()
    name = a.get("name") or ""
    if action == "save":
        return save_layout(name)
    if action == "restore":
        return restore_layout(name)
    if action == "delete":
        return delete_layout(name)
    return list_layouts()


def where_was_i(a=None):
    """What was open last time, plus the last few things he asked."""
    last = _load().get(LAST)
    parts = []
    if last and last.get("windows"):
        parts.append(f"Windows open at {last['saved'].replace('T', ' ')}: {describe(last['windows'])}.")
    try:
        from datetime import timedelta
        from skills import recap
        asked = []
        for day in (datetime.now().date() - timedelta(days=1), datetime.now().date()):
            asked += [f"{at} {text}" for at, kind, text in recap.day_events(day) if kind == "asked"]
        if asked:
            parts.append("Last things he asked: " + " | ".join(asked[-4:]) + ".")
    except Exception as e:  # noqa: BLE001
        print(f"[layouts] recap: {e}")
    if not parts:
        return "Nothing saved about what he was doing yet (the last session is saved every few minutes)."
    return (" ".join(parts) + " Tell him briefly what he seemed to be working on, and offer to restore his "
            "last session (window_layout restore, name 'last session').")


# ---------- autosave ----------
def autosave():
    windows = snapshot()
    if len(windows) >= 2:   # an empty desktop (or just the screensaver) never overwrites it
        data = _load()
        data[LAST] = {"saved": datetime.now().isoformat(timespec="minutes"), "windows": windows}
        _save(data)


def start():
    global _started
    every = float(getattr(config, "LAYOUT_AUTOSAVE_MIN", 10) or 0)
    if _started or not IS_WINDOWS or every <= 0:
        return
    _started = True

    def loop():
        while True:
            time.sleep(every * 60)
            try:
                autosave()
            except Exception as e:  # noqa: BLE001
                print(f"[layouts] autosave: {e}")
    threading.Thread(target=loop, daemon=True, name="layouts").start()


# ---------- plain commands (brain/offline.py) ----------
def parse(t):
    m = re.fullmatch(r"save (?:this|my|the)? ?(?:window )?(?:layout|setup|windows)(?: as| called| named)? (.+?)"
                     r"(?: layout)?", t)
    if m:
        return "window_layout", {"action": "save", "name": m.group(1)}
    m = re.fullmatch(r"(?:restore|load|bring back|put back|open) (?:my |the )?(.+?) (?:layout|setup)", t)
    if m and m.group(1) not in ("window", "last"):
        return "window_layout", {"action": "restore", "name": m.group(1)}
    if re.fullmatch(r"(?:restore|bring back|reopen) (?:my |the )?(?:last|previous) (?:session|windows|layout)", t):
        return "window_layout", {"action": "restore", "name": LAST}
    if re.fullmatch(r"(?:list|show|what are) (?:my |the )?(?:saved )?layouts", t):
        return "window_layout", {"action": "list"}
    return None


SKILLS = [
    {
        "name": "window_layout",
        "description": ("Window layouts on the PC: save where his windows are under a name ('save this layout as "
                        "study'), restore one (moves open windows back, opens missing apps), list or delete them. "
                        "name 'last session' = what was open a few minutes before he left."),
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["save", "restore", "list", "delete"]},
            "name": {"type": "string", "description": "The layout's name, e.g. 'study', 'coding', 'last session'"}},
            "required": ["action"]},
        "run": window_layout,
    },
    {
        "name": "where_was_i",
        "description": ("'Where was I?' / 'what was I working on?': the windows he had open last and the last "
                        "things he asked, so he can pick up where he left off."),
        "parameters": {"type": "object", "properties": {}},
        "run": where_was_i,
    },
]
