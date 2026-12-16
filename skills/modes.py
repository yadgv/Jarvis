"""Focus mode and game mode.

Focus mode ("focus for 45 minutes"): Windows notification banners off,
distracting sites closed when they come to the front, Hikari's own
unprompted remarks held back, and a check-in when the time is up.

Game mode ("game mode on", or "yes" when Hikari sees a game and asks): Hikari never takes the focus from the game. The orb and its panel
hide, windows like the whiteboard aren't opened, and he only speaks when
spoken to (timers and alarms still go off, out loud only). Anything else he
wanted to say waits until the game is over.

main.py wraps its `say` with gated() and calls start(). gui.py asks
quiet_ui() each frame.
"""
import re
import sys
import threading
import time

from brain import memory
from skills import timers

FILE = "focus.json"
DEFAULT_SITES = ["youtube", "reddit", "instagram", "tiktok", "netflix", "twitch",
                 "facebook", "twitter", "x.com", "discord", "snapchat"]
BROWSERS = ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe")
# Tools that open a window of their own: not while he's gaming.
WINDOW_TOOLS_FROM = ("whiteboard", "workspace", "viewer3d", "pointer", "hud", "hudwin", "visuals", "diagram")
WATCH_EVERY = 2.0
GAME_AUTO_EVERY = 3.0

_lock = threading.Lock()
_focus = {"until": 0.0, "sites": [], "minutes": 0, "timer": None, "saved": None}
_game = {"on": False, "asked": None, "asked_at": 0.0, "open": False}   # asked: the window he was asked about
_held = []          # things he'd have been told unprompted, kept for later
_focus_offer = {"at": 0.0, "minutes": 30}   # "Want focus mode for half an hour?" (skills/screen_time.py)
_started = False


# ----- state -----
def focus_on() -> bool:
    return _focus["until"] > time.time()


def game_on() -> bool:
    return _game["on"]


def quiet_ui() -> bool:
    """True while nothing of Hikari's may appear on screen."""
    return game_on()


def blocks_tool(module_name: str) -> bool:
    return game_on() and module_name in WINDOW_TOOLS_FROM


# ----- speaking -----
_URGENT = re.compile(r"^Sir, (your .+ is done|it's time:|it's time for \w+\.|\w+ is in \d+ minutes?, at)")


def gated(say):
    """Wrap main.py's say: in focus or game mode, lines he didn't ask for wait
    (timers and alarms still speak)."""
    def wrapped(text):
        if (focus_on() or game_on()) and not _URGENT.match(str(text)):
            with _lock:
                _held.append(str(text))
            print(f"[modes] held for later: {text}")
            return
        say(text)
    wrapped.inner = say
    return wrapped


def _release_held():
    with _lock:
        items, _held[:] = list(_held), []
    if items:
        # In its own thread: this can be called from the orb's window (a hotkey
        # while gaming), and speaking there would freeze the window.
        fn = getattr(timers.announce, "inner", timers.announce)
        threading.Thread(target=fn, args=("While you were busy: " + " ".join(items),),
                         daemon=True, name="modes-held").start()


# ----- Windows notifications -----
_REG = [  # (key, value, "off" value)
    (r"Software\Microsoft\Windows\CurrentVersion\PushNotifications", "ToastEnabled", 0),
    (r"Software\Microsoft\Windows\CurrentVersion\Notifications\Settings",
     "NOC_GLOBAL_SETTING_TOASTS_ENABLED", 0),
]


def _notifications(off: bool, saved=None):
    """Turn Windows notification banners off (returns the old values) or put
    the saved values back."""
    if sys.platform != "win32":
        return {}
    import winreg
    old = {}
    for key, name, off_value in _REG:
        try:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
                try:
                    old[name] = winreg.QueryValueEx(k, name)[0]
                except FileNotFoundError:
                    old[name] = None
                if off:
                    winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, off_value)
                elif saved is not None and name in saved:
                    if saved[name] is None:
                        try:
                            winreg.DeleteValue(k, name)
                        except FileNotFoundError:
                            pass
                    else:
                        winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(saved[name]))
        except OSError as e:
            print(f"[focus] notifications {name}: {e}")
    return old


# ----- the window in front (Windows) -----
def _front():
    """(title, exe name, full screen?) of the window in front, or None."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return None
    buf = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(hwnd, buf, 512)
    title = buf.value
    cls = ctypes.create_unicode_buffer(256)
    u.GetClassNameW(hwnd, cls, 256)
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    exe = full_path = ""
    h = k.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
    if h:
        size = wintypes.DWORD(512)
        path = ctypes.create_unicode_buffer(512)
        if k.QueryFullProcessImageNameW(h, 0, path, ctypes.byref(size)):
            full_path = path.value.lower()
            exe = full_path.rsplit("\\", 1)[-1]
        k.CloseHandle(h)
    full = False
    if cls.value not in ("Progman", "WorkerW", "Shell_TrayWnd") and exe not in ("explorer.exe",):
        r = wintypes.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))

        class MI(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        mi = MI()
        mi.cbSize = ctypes.sizeof(MI)
        mon = u.MonitorFromWindow(hwnd, 2)
        if mon and u.GetMonitorInfoW(mon, ctypes.byref(mi)):
            m = mi.rcMonitor
            full = r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom
            # A maximised app has a title bar; a full-screen game doesn't.
            if u.GetWindowLongW(hwnd, -16) & 0x00C00000 == 0x00C00000:
                full = False
    return title, exe, full, full_path, hwnd


# Where games live. A window only counts as a game if it comes from one of
# these (full screen alone isn't enough: maximised apps with a hidden taskbar,
# Windows' own overlays and Hikari's pointer all cover the screen too).
GAME_FOLDERS = ("\\steamapps\\common\\", "\\epic games\\", "\\riot games\\", "\\xboxgames\\",
                "\\windowsapps\\microsoft.minecraft", "\\ubisoft game launcher\\games\\",
                "\\ea games\\", "\\gog galaxy\\games\\", "\\battle.net\\", "\\rockstar games\\")
GAME_EXES = ("robloxplayerbeta.exe", "minecraft.exe", "valorant.exe", "valorant-win64-shipping.exe",
             "fortniteclient-win64-shipping.exe", "leagueclient.exe", "league of legends.exe",
             "cs2.exe", "csgo.exe", "rocketleague.exe", "overwatch.exe", "gta5.exe")


NOT_GAMES = BROWSERS + ("explorer.exe", "vlc.exe", "applemusic.exe", "itunes.exe", "powerpnt.exe",
                        "code.exe", "claude.exe", "searchhost.exe", "startmenuexperiencehost.exe",
                        "shellexperiencehost.exe", "lockapp.exe", "textinputhost.exe", "applicationframehost.exe")


def looks_like_game(title: str, exe: str, full: bool, path: str = "") -> bool:
    """A known game, a window from a game launcher's folder, or a full-screen
    window with no title bar that isn't a browser, a player or Hikari.
    Only used to ASK about game mode, never to switch it on."""
    if not exe:
        return False
    exe, path = exe.lower(), (path or "").lower()
    if exe in GAME_EXES or (exe in ("javaw.exe", "java.exe") and "minecraft" in (title or "").lower()):
        return True
    if any(f in path for f in GAME_FOLDERS):
        return True
    return full and exe not in NOT_GAMES and not exe.startswith("python")


ASK_AGAIN = 30 * 60   # seconds before asking about the same game window again
ANSWER_WITHIN = 120   # seconds a "yes" counts as the answer


def _offer(hwnd, title):
    """A game came to the front: ask once, out loud, if he wants game mode."""
    if game_on() or _game["asked"] == hwnd and time.time() - _game["asked_at"] < ASK_AGAIN:
        return
    _game.update(asked=hwnd, asked_at=time.time(), open=True)
    name = (title or "").split(" - ")[0].strip()[:40]
    say = getattr(timers.announce, "inner", timers.announce)
    say(f"Sir, looks like you're playing{' ' + name if name else ''}. Want game mode on?")


# Only a short answer counts ("yes", "sure, go ahead"): "okay, what's the
# weather" or "please open Chrome" is a new request, not a yes.
_TAIL = r"(?:\W+(?:please|sir|jarvis|thanks|thank you|go ahead|do it|turn it on|not now|game mode|for now))*\W*"
_YES = re.compile(r"\W*(?:hey jarvis\W*)?(?:yes|yeah|yep|yup|sure|ok(?:ay)?|please|go ahead|do it|turn it on)" + _TAIL, re.I)
_NO = re.compile(r"\W*(?:hey jarvis\W*)?(?:no|nah|nope|not now|don'?t)(?:\W+thanks|\W+sir|\W+no)*\W*", re.I)
_SWITCH = re.compile(r"\W*(?:hey jarvis\W*)?(?:turn |switch |put )?(?:on |off )?(?:the )?game ?mode(?: on| off)?\W*"
                     r"(?:please)?\W*", re.I)


def offer_focus(minutes=30):
    """Hikari just asked "Want focus mode for half an hour?": a plain yes in the next two minutes starts it."""
    _focus_offer.update(at=time.time(), minutes=minutes)


_YES_FOCUS = re.compile(r"\W*(?:yes|yeah|yep|yup|sure|ok(?:ay)?|please|go ahead|do it|let'?s do it|start it)"
                        r"(?:\W+(?:please|sir|thanks|go ahead|do it|focus mode|start it))*\W*", re.I)


def quick(text: str):
    """His answer to "Want game mode on?" / "Want focus mode...?", or "game mode on/off": the reply,
    with no model. None when it's neither."""
    t = (text or "").strip()
    if _focus_offer["at"] and time.time() - _focus_offer["at"] < ANSWER_WITHIN and not focus_on():
        if _YES_FOCUS.fullmatch(t) or _NO.fullmatch(t):
            _focus_offer["at"] = 0.0
        if _YES_FOCUS.fullmatch(t):
            return start_focus({"minutes": _focus_offer["minutes"]})
        if _NO.fullmatch(t):
            return "Okay, no focus mode."
    if _SWITCH.fullmatch(t):
        off = re.search(r"\boff\b", t, re.I)
        return set_game_mode({"mode": "off" if off else "on"})
    if _game["open"] and time.time() - _game["asked_at"] < ANSWER_WITHIN and not game_on():
        if _YES.fullmatch(t) or _NO.fullmatch(t):
            _game["open"] = False
        if _YES.fullmatch(t):
            return set_game_mode({"mode": "on"})
        if _NO.fullmatch(t):
            return "Okay, no game mode."
    return None


def distracting(title: str, url: str, sites) -> str:
    """The blocked site this tab is on, or ''."""
    t, u = (title or "").lower(), (url or "").lower()
    for s in sites:
        s = s.lower().strip()
        if not s:
            continue
        if s in ("x", "x.com", "twitter"):
            if re.search(r"//(www\.)?(x|twitter)\.com", u) or re.search(r"/ x\b", t) or "twitter" in t:
                return s
        elif s in u or s in t:
            return s
    return ""


def _close_tab():
    import ctypes
    u = ctypes.windll.user32
    u.keybd_event(0x11, 0, 0, 0)       # Ctrl down
    u.keybd_event(0x57, 0, 0, 0)       # W
    u.keybd_event(0x57, 0, 2, 0)
    u.keybd_event(0x11, 0, 2, 0)


def _watch_once():
    front = _front()
    if not front:
        return
    title, exe, full, path, hwnd = front
    if getattr(_cfg(), "GAME_MODE_ASK", True) and looks_like_game(title, exe, full, path):
        _offer(hwnd, title)
    if focus_on() and exe in BROWSERS:
        url = ""
        try:
            from skills import browser_bridge
            page = browser_bridge.current(title) or {}
            url = page.get("url", "")
        except Exception as exc:
            print("[modes] couldn't read the browser page ({}: {})".format(type(exc).__name__, exc))
        site = distracting(title, url, _focus["sites"])
        if site:
            print(f"[focus] closing {site} tab: {title}")
            _close_tab()


def _cfg():
    import config
    return config


def start():
    """Background watcher (main.py calls this); also cleans up a focus session
    that was running when Hikari was closed."""
    global _started
    if _started:
        return
    _started = True
    left = memory._read(FILE, {})
    if left.get("saved") is not None:
        if left.get("until", 0) > time.time():
            _begin(left["minutes"], left["sites"], until=left["until"], saved=left["saved"])
        else:
            _notifications(False, left["saved"])
            memory._write(FILE, {})

    def loop():
        while True:
            try:
                was = game_on()
                _watch_once()
                if was and not game_on():
                    _release_held()
            except Exception as e:
                print(f"[modes] watch failed: {e}")
            time.sleep(WATCH_EVERY)
    threading.Thread(target=loop, daemon=True, name="modes").start()


# ----- focus sessions -----
def _begin(minutes, sites, until=None, saved=None):
    until = until or time.time() + minutes * 60
    if saved is None and focus_on():
        saved = _focus["saved"]          # already off: keep the values from before
    if saved is None:
        saved = _notifications(True)
    else:
        _notifications(True)
    t = threading.Timer(max(1, until - time.time()), _end, kwargs={"checkin": True})
    t.daemon = True
    with _lock:
        if _focus["timer"]:
            _focus["timer"].cancel()
        _focus.update(until=until, sites=list(sites), minutes=minutes, timer=t, saved=saved)
    memory._write(FILE, {"until": until, "sites": list(sites), "minutes": minutes, "saved": saved})
    _focus["began"] = time.time()
    try:
        from skills import screen_time
        screen_time.session_begin()
    except Exception as e:  # noqa: BLE001
        print(f"[focus] screen time: {e}")
    t.start()


def _session_report():
    """What he used during the focus session (from screen time), and the minutes go into study stats."""
    began = _focus.pop("began", 0.0)
    try:
        from skills import screen_time, study
        spent = screen_time.session_end()
        if began:
            study.log_study((time.time() - began) / 60)
        return screen_time.session_line(spent, list(_focus["sites"]) + screen_time.FOCUS_APPS)
    except Exception as e:  # noqa: BLE001
        print(f"[focus] session report: {e}")
        return ""


def _end(checkin=False):
    with _lock:
        if _focus["timer"]:
            _focus["timer"].cancel()
        saved, minutes = _focus["saved"], _focus["minutes"]
        _focus.update(until=0.0, timer=None, saved=None)
    _notifications(False, saved)
    memory._write(FILE, {})
    used = _session_report()
    if checkin:
        say = getattr(timers.announce, "inner", timers.announce)
        say(f"Sir, your {minutes:g} minute focus session is over. Nicely done. " + (used + " " if used else "") +
            "How did it go? Want a short break or another round?")
    if not game_on():
        _release_held()
    return used


def start_focus(a):
    minutes = float(a.get("minutes") or 45)
    if minutes <= 0:
        return "The focus time must be more than zero minutes."
    sites = a.get("block_sites") or DEFAULT_SITES
    allow = [s.lower() for s in (a.get("allow_sites") or [])]
    sites = [s for s in sites if s.lower() not in allow]
    _begin(minutes, sites)
    m = int(minutes) if minutes == int(minutes) else minutes
    return (f"Focus mode on for {m} minutes. Notifications off; {', '.join(sites[:6])}"
            f"{' and more' if len(sites) > 6 else ''} will be closed if opened. I'll check in at the end.")


def stop_focus(a=None):
    if not focus_on():
        return "Focus mode isn't on."
    left = (_focus["until"] - time.time()) / 60
    used = _end()
    return (f"Focus mode off, with {left:.0f} minutes to spare. Notifications are back on." +
            (f" {used}" if used else ""))


def focus_status(a=None):
    if not focus_on():
        return "Focus mode is off." + (" Game mode is on." if game_on() else "")
    left = (_focus["until"] - time.time()) / 60
    so_far = ""
    try:
        from skills import screen_time
        with screen_time._lock:
            spent = dict(screen_time._session or {})
        so_far = screen_time.session_line(spent, list(_focus["sites"]) + screen_time.FOCUS_APPS)
    except Exception:  # noqa: BLE001
        pass
    return f"Focus mode: {left:.0f} minutes left." + (f" So far: {so_far}" if so_far else "")


def set_game_mode(a):
    on = str(a.get("mode", "on")).lower() in ("on", "true", "yes", "1")
    was = game_on()
    _game["on"] = on
    if was and not on:
        _release_held()
    return ("Game mode on: I'll stay hidden and won't take the focus from your game. "
            "Talk to me any time." if on else "Game mode off.")


SKILLS = [
    {
        "name": "start_focus",
        "description": ("Focus mode for a while ('focus for 45 minutes', 'study mode'): turns off Windows "
                        "notifications, closes distracting sites (YouTube, Reddit, TikTok...) if he opens "
                        "them, nudges him off Discord/Steam/games and apps past their daily limit, holds back "
                        "non-urgent remarks, and checks in at the end with what he used (screen time)."),
        "parameters": {
            "type": "object",
            "properties": {
                "minutes": {"type": "number", "description": "How long, default 45"},
                "block_sites": {"type": "array", "items": {"type": "string"},
                                "description": "Only if he names sites to block; otherwise leave out"},
                "allow_sites": {"type": "array", "items": {"type": "string"},
                                "description": "Sites he wants allowed, e.g. ['youtube']"},
            },
        },
        "run": start_focus,
    },
    {
        "name": "stop_focus",
        "description": "End focus mode early.",
        "parameters": {"type": "object", "properties": {}},
        "run": stop_focus,
    },
    {
        "name": "focus_status",
        "description": "Is focus or game mode on, and how long is left.",
        "parameters": {"type": "object", "properties": {}},
        "run": focus_status,
    },
    {
        "name": "game_mode",
        "description": ("Game mode on/off. On: Hikari hides his orb, opens no windows and never "
                        "takes the focus from the game; he only speaks when spoken to. When a game comes "
                        "to the front he asks first; it only turns on when he says so."),
        "parameters": {
            "type": "object",
            "properties": {"mode": {"type": "string", "enum": ["on", "off"]}},
            "required": ["mode"],
        },
        "run": set_game_mode,
    },
]
