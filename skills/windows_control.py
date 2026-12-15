"""More of the PC by voice: windows, running apps, power, Wi-Fi/Bluetooth, the
Recycle Bin, screenshots, installing programs, and how the PC is doing.

'Put Chrome on the left', 'minimise everything', 'switch to Word',
'close Spotify', 'restart the PC in 10 minutes', 'turn Bluetooth off',
'how's my battery?', 'install VLC', 'take a screenshot'.

Permission tiers (brain/permissions.py): reading, arranging and switching are
safe; anything that can lose work, cut him off or change what's installed asks
first (CONFIRM, then his yes in a later turn). Windows only; other systems say so.
Nothing here runs a command he or the model typed: every action is a fixed call.
"""
import os
import re
import subprocess
import sys
import threading
import time

IS_WINDOWS = sys.platform == "win32"
NOT_WINDOWS = "That only works on the Windows PC."

# Never closed, whatever is asked: Windows itself, security, and Hikari.
VITAL = {"system", "csrss.exe", "winlogon.exe", "lsass.exe", "services.exe", "smss.exe", "wininit.exe",
         "svchost.exe", "dwm.exe", "explorer.exe", "msmpeng.exe", "securityhealthservice.exe",
         "python.exe", "pythonw.exe", "python3.exe", "python3.13.exe", "py.exe", "code.exe",
         "conhost.exe", "fontdrvhost.exe", "registry", "memory compression", "audiodg.exe"}

SW = {"minimize": 6, "maximize": 3, "restore": 9}
WM_CLOSE = 0x0010


def _quiet(e, where):
    print(f"[windows_control] {where}: {e}")


# ---------- windows ----------
def _windows():
    """Visible top-level windows: [{hwnd, title, app, minimized}]."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if not n:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        found.append({"hwnd": hwnd, "title": buf.value, "pid": pid.value,
                      "app": _proc_name(pid.value), "minimized": bool(user32.IsIconic(hwnd))})
        return True

    user32.EnumWindows(each, 0)
    skip = {"program manager", "windows input experience", "settings", ""}
    return [w for w in found if w["title"].strip().lower() not in skip]


def _proc_name(pid):
    try:
        import psutil
        return psutil.Process(pid).name()
    except Exception:
        return ""


def _words(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def find_window(name, windows):
    """The window whose title or app best matches what he called it."""
    want = _words(name) - {"the", "my", "window", "app", "a"}
    if not want:
        return None
    best, score = None, 0
    for w in windows:
        app = re.sub(r"\.exe$", "", (w.get("app") or "").lower())
        have = _words(w["title"]) | _words(app)
        s = 2 * len(want & _words(app)) + len(want & have)
        if (name or "").lower().strip() in w["title"].lower():
            s += 2
        if s > score:
            best, score = w, s
    return best


def _keys(*combo):
    import pyautogui
    pyautogui.hotkey(*combo)


def _focus(w):
    import ctypes
    user32 = ctypes.windll.user32
    if w.get("minimized"):
        user32.ShowWindow(w["hwnd"], SW["restore"])
    user32.keybd_event(0x12, 0, 0, 0)   # a tap of Alt lets Windows hand over the foreground
    user32.keybd_event(0x12, 0, 2, 0)
    user32.SetForegroundWindow(w["hwnd"])


def _show(w, how):
    import ctypes
    ctypes.windll.user32.ShowWindow(w["hwnd"], SW[how])


def _close(w):
    import ctypes
    ctypes.windll.user32.PostMessageW(w["hwnd"], WM_CLOSE, 0, 0)


def _window_ask(a):
    return ""  # Dec 15 (ziad: fewer asks): closing a window is safe; the app itself asks about unsaved work


def window_control(a):
    if not IS_WINDOWS:
        return NOT_WINDOWS
    action = (a.get("action") or "list").lower()
    if action in ("show_desktop", "minimize_all"):
        _keys("win", "d")
        return "Showing the desktop."
    try:
        wins = _windows()
    except Exception as e:
        return f"Couldn't read the windows: {e}"
    if action == "list":
        names = []
        for w in wins[:20]:
            label = w["title"][:60] + (" (minimised)" if w["minimized"] else "")
            names.append(label)
        return "Open windows: " + "; ".join(names) if names else "No windows are open."
    w = find_window(a.get("name") or "", wins)
    if w is None:
        return f"No open window looks like '{a.get('name') or ''}'. Open windows: " + \
            "; ".join(x["title"][:40] for x in wins[:12])
    title = w["title"][:50]
    try:
        if action == "focus":
            _focus(w)
            return f"Switched to {title}."
        if action in SW:
            _show(w, action)
            return f"{action.capitalize()}d {title}." if action != "minimize" else f"Minimised {title}."
        if action == "close":
            _close(w)
            return f"Asked {title} to close."
        if action in ("snap_left", "snap_right", "next_monitor", "previous_monitor", "fullscreen"):
            _focus(w)
            time.sleep(0.15)
            if action == "snap_left":
                _keys("win", "left")
            elif action == "snap_right":
                _keys("win", "right")
            elif action == "next_monitor":
                _keys("win", "shift", "right")
            elif action == "previous_monitor":
                _keys("win", "shift", "left")
            else:
                _show(w, "maximize")
            return f"Done: {title} {action.replace('_', ' ')}."
    except Exception as e:
        return f"Couldn't {action} {title}: {e}"
    return f"Unknown window action '{action}'."


# ---------- running apps ----------
def _processes():
    import psutil
    out = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            out.append((p.info["name"] or "", p.info["memory_info"].rss if p.info["memory_info"] else 0))
        except Exception:
            continue
    return out


def _exe(name):
    n = (name or "").strip().lower()
    n = re.sub(r"^(?:the|my)\s+", "", n).replace(" app", "").strip()
    return n if n.endswith(".exe") else n.replace(" ", "") + ".exe"


def _match_process(name):
    """The real .exe name for 'spotify' / 'chrome' / 'word', or None."""
    want = _exe(name)
    stem = want[:-4]
    aliases = {"word": "winword", "excel": "excel", "powerpoint": "powerpnt", "edge": "msedge",
               "teams": "ms-teams", "vscode": "code", "visualstudiocode": "code", "applemusic": "applemusic"}
    stem = aliases.get(stem, stem)
    names = {n.lower() for n, _ in _processes()}
    if stem + ".exe" in names:
        return stem + ".exe"
    close = sorted(n for n in names if n.startswith(stem) or stem in n)
    return close[0] if close else None


def _close_app_ask(a):
    if a.get("action", "close") == "list" or not a.get("force"):
        return ""  # Dec 15: a normal close is safe (the app asks about unsaved work); force-close still asks
    how = "force-close" if a.get("force") else "close"
    extra = " (unsaved work is lost)" if a.get("force") else ""
    return f"{how} {a.get('name') or 'that app'}{extra}"


def close_app(a):
    if not IS_WINDOWS:
        return NOT_WINDOWS
    if (a.get("action") or "close") == "list":
        try:
            procs = {}
            for n, mem in _processes():
                procs[n] = procs.get(n, 0) + mem
        except Exception as e:
            return f"Couldn't list apps: {e}"
        top = sorted(((m, n) for n, m in procs.items() if n.lower() not in VITAL), reverse=True)[:10]
        return "Biggest running apps: " + ", ".join(f"{n[:-4] if n.lower().endswith('.exe') else n} "
                                                    f"({m // 2**20} MB)" for m, n in top)
    exe = _match_process(a.get("name") or "")
    if not exe:
        return f"'{a.get('name')}' isn't running."
    if exe.lower() in VITAL:
        return f"Refused: {exe} is part of Windows or Hikari itself, so it isn't closed."
    cmd = ["taskkill", "/IM", exe] + (["/F"] if a.get("force") else [])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    except Exception as e:
        return f"Couldn't close {exe}: {e}"
    if r.returncode != 0 and not a.get("force"):
        return f"{exe} didn't close politely ({(r.stderr or r.stdout).strip()[:120]}). He can say 'force close it'."
    return f"Closed {exe[:-4]}."


# ---------- power ----------
_timer = None


def _power_ask(a):
    action = a.get("action", "")
    if action in ("lock", "cancel", "sleep"):
        return ""  # Dec 15: sleep loses nothing
    if action in ("shutdown", "shut_down", "restart") and float(a.get("minutes") or 0) >= 5:
        return ""  # Dec 15: a timed shutdown/restart can be cancelled ("cancel the shutdown"), so no ask
    when = f" in {int(a['minutes'])} minutes" if a.get("minutes") else " now"
    lose = "" if action == "sleep" else " (unsaved work in open apps may be lost)"
    return f"{action.replace('_', ' ')} the PC{when}{lose}"


def _sleep(hibernate=False):
    import ctypes
    ctypes.windll.powrprof.SetSuspendState(bool(hibernate), False, False)


def pc_power(a):
    global _timer
    if not IS_WINDOWS:
        return NOT_WINDOWS
    action = (a.get("action") or "").lower()
    minutes = max(0, min(24 * 60, int(a.get("minutes") or 0)))
    if action == "cancel":
        if _timer:
            _timer.cancel()
            _timer = None
        subprocess.run(["shutdown", "/a"], capture_output=True, timeout=10)
        return "Cancelled; the PC stays on."
    if action == "lock":
        import ctypes
        ctypes.windll.user32.LockWorkStation()
        return "Locked."
    secs = minutes * 60
    flags = {"shut_down": ["/s"], "restart": ["/r"], "sign_out": ["/l"]}
    if action in flags:
        if action == "sign_out" and secs:
            return "Sign out can't be delayed; say it again when he's ready."
        cmd = ["shutdown"] + flags[action] + ([] if action == "sign_out" else ["/t", str(max(secs, 5))])
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if r.returncode != 0:
            return f"Windows refused: {(r.stderr or r.stdout).strip()[:150]}"
        return f"OK: {action.replace('_', ' ')} {'in ' + str(minutes) + ' minutes' if minutes else 'in a few seconds'}." \
               " Say 'cancel the shutdown' to stop it."
    if action in ("sleep", "hibernate"):
        if _timer:
            _timer.cancel()
        _timer = threading.Timer(max(secs, 3), _sleep, kwargs={"hibernate": action == "hibernate"})
        _timer.daemon = True
        _timer.start()
        return f"Going to {action} {'in ' + str(minutes) + ' minutes' if minutes else 'in a moment'}."
    return "Say sleep, hibernate, restart, shut_down, sign_out, lock or cancel."


# ---------- Wi-Fi / Bluetooth ----------
_RADIO_PS = r"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
Function Await($t, $r) { $n = $asTask.MakeGenericMethod($r); $x = $n.Invoke($null, @($t)); $x.Wait(-1) | Out-Null; $x.Result }
[Windows.Devices.Radios.Radio,Windows.System.Devices,ContentType=WindowsRuntime] | Out-Null
[Windows.Devices.Radios.RadioAccessStatus,Windows.System.Devices,ContentType=WindowsRuntime] | Out-Null
Await ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus]) | Out-Null
$radios = Await ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]])
$r = $radios | ? { $_.Kind -eq '__KIND__' }
if (-not $r) { 'none'; exit }
if ('__STATE__' -ne 'status') { [Windows.Devices.Radios.RadioState,Windows.System.Devices,ContentType=WindowsRuntime] | Out-Null; Await ($r[0].SetStateAsync('__STATE__')) ([Windows.Devices.Radios.RadioAccessStatus]) | Out-Null }
$r[0].State
"""


def _ps(script, timeout=30):
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                       capture_output=True, text=True, timeout=timeout)
    return (r.stdout or "").strip() or (r.stderr or "").strip()


def _radio_ask(a):
    if (a.get("kind") or "").lower() == "wifi" and (a.get("state") or "").lower() == "off":
        return "turn Wi-Fi off (Hikari loses the internet until it's back on)"
    return ""


def radio(a):
    if not IS_WINDOWS:
        return NOT_WINDOWS
    kind = {"wifi": "WiFi", "wi-fi": "WiFi", "bluetooth": "Bluetooth"}.get((a.get("kind") or "").lower())
    state = {"on": "On", "off": "Off", "status": "status"}.get((a.get("state") or "status").lower())
    if not kind or not state:
        return "Say wifi or bluetooth, and on, off or status."
    try:
        out = _ps(_RADIO_PS.replace("__KIND__", kind).replace("__STATE__", state))
    except Exception as e:
        return f"Couldn't reach the {kind} switch: {e}"
    last = out.splitlines()[-1].strip() if out else ""
    if last == "none":
        return f"This PC has no {kind} radio Windows lets apps switch."
    if last in ("On", "Off"):
        return f"{kind} is {last.lower()}."
    return f"Windows didn't say ({out[:150]})."


# ---------- status ----------
def system_status(a):
    import shutil
    parts = []
    try:
        import psutil
        b = psutil.sensors_battery()
        if b:
            left = ""
            if not b.power_plugged and b.secsleft and b.secsleft > 0:
                left = f", about {b.secsleft // 3600} h {b.secsleft % 3600 // 60} min left"
            parts.append(f"battery {int(b.percent)}%{' charging' if b.power_plugged else ''}{left}")
        parts.append(f"CPU {psutil.cpu_percent(interval=0.5):.0f}%")
        vm = psutil.virtual_memory()
        parts.append(f"memory {vm.percent:.0f}% used ({vm.available // 2**30} GB free)")
        up = time.time() - psutil.boot_time()
        parts.append(f"on for {int(up // 86400)} d {int(up % 86400 // 3600)} h")
    except Exception as e:
        _quiet(e, "psutil")
    try:
        drive = os.path.splitdrive(os.path.expanduser("~"))[0] + "\\" if IS_WINDOWS else "/"
        du = shutil.disk_usage(drive)
        parts.append(f"disk {drive.rstrip(chr(92))} {du.free // 2**30} GB free of {du.total // 2**30} GB")
    except Exception as e:
        _quiet(e, "disk")
    if IS_WINDOWS:
        try:
            out = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True,
                                 timeout=8).stdout
            m = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.M)
            if m:
                parts.append(f"Wi-Fi '{m.group(1).strip()}'")
        except Exception as e:
            _quiet(e, "wifi")
    return ("PC: " + ", ".join(parts) + ".") if parts else "Couldn't read the PC's status."


# ---------- recycle bin / screenshot ----------
def _empty_ask(a):
    return "empty the Recycle Bin (those files are gone for good)"


def empty_recycle_bin(a):
    if not IS_WINDOWS:
        return NOT_WINDOWS
    import ctypes
    r = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7)  # no confirm, progress or sound
    return "Recycle Bin emptied." if r in (0, -2147418113) else f"Windows said no (code {r})."


def screenshot(a):
    from PIL import ImageGrab
    folder = os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("Hikari %Y-%m-%d %H-%M-%S.png"))
    try:
        ImageGrab.grab(all_screens=True).save(path)
    except Exception as e:
        return f"Couldn't take the screenshot: {e}"
    return f"Saved a screenshot to Pictures\\Screenshots ({os.path.basename(path)})."


# ---------- installing programs (winget) ----------
_ID = re.compile(r"^[A-Za-z0-9][\w.+-]{1,100}$")


def _apps_ask(a):
    action = a.get("action", "search")
    if action in ("search", "list_updates", "upgrade"):
        return ""  # Dec 15: updating one app he already has is safe
    if action == "upgrade_all":
        target = "every app that has an update"
    else:
        target = a.get("id") or a.get("query") or "that app"
    return f"{action.replace('_', ' ')} {target} with winget"


def _winget(args, timeout=60):
    r = subprocess.run(["winget"] + args + ["--disable-interactivity"], capture_output=True, text=True,
                       timeout=timeout, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def parse_winget_table(text, limit=6):
    """[(name, id)] from winget search/upgrade output."""
    rows, started = [], False
    for line in text.splitlines():
        if re.match(r"^-{5,}", line.strip()):
            started = True
            continue
        if not started or not line.strip():
            continue
        cols = re.split(r"\s{2,}", line.strip())
        if len(cols) >= 2 and _ID.match(cols[1]):
            rows.append((cols[0], cols[1]))
        if len(rows) >= limit:
            break
    return rows


def manage_apps(a):
    if not IS_WINDOWS:
        return NOT_WINDOWS
    action = (a.get("action") or "search").lower()
    import shutil
    if not shutil.which("winget"):
        return "winget (App Installer) isn't on this PC; he can get it from the Microsoft Store."
    try:
        if action == "search":
            q = (a.get("query") or "").strip()
            if not q:
                return "What should I search for?"
            code, out = _winget(["search", q, "--accept-source-agreements"])
            rows = parse_winget_table(out)
            if not rows:
                return f"winget found nothing for '{q}'."
            return ("Found: " + "; ".join(f"{n} (id {i})" for n, i in rows) +
                    ". To install, call manage_apps action=install with the exact id he picked.")
        if action == "list_updates":
            code, out = _winget(["upgrade", "--accept-source-agreements"])
            rows = parse_winget_table(out, limit=15)
            return ("Updates waiting: " + ", ".join(n for n, _ in rows)) if rows else "Everything is up to date."
        if action == "upgrade_all":
            code, out = _winget(["upgrade", "--all", "--silent", "--accept-package-agreements",
                                 "--accept-source-agreements"], timeout=1800)
            return "Updated his apps." if code == 0 else f"Some updates failed: {out.strip()[-200:]}"
        pkg = (a.get("id") or "").strip()
        if not _ID.match(pkg):
            return "Search first and use the exact winget id (like VideoLAN.VLC)."
        verb = {"install": "install", "uninstall": "uninstall", "upgrade": "upgrade"}.get(action)
        if not verb:
            return "Say search, install, uninstall, upgrade, list_updates or upgrade_all."
        extra = ["--accept-package-agreements"] if verb != "uninstall" else []
        code, out = _winget([verb, "-e", "--id", pkg, "--silent", "--accept-source-agreements"] + extra,
                            timeout=1800)
        return f"Done: {verb}ed {pkg}." if code == 0 else f"winget couldn't {verb} {pkg}: {out.strip()[-200:]}"
    except subprocess.TimeoutExpired:
        return "winget took too long; it may still be working in the background."
    except Exception as e:
        return f"winget failed: {e}"


def my_permissions(a):
    import skills
    from brain import permissions
    return permissions.summary(skills.SKILLS)


SKILLS = [
    {
        "name": "window_control",
        "description": ("Arrange his open windows: list them, switch to (focus) one, minimise, maximise, restore, "
                        "close, snap it to the left or right half, move it to the next or previous monitor, or "
                        "show the desktop (minimise all). name = words from the window's title or app, e.g. "
                        "'chrome', 'word', 'spotify'. Closing asks first."),
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["list", "focus", "minimize", "maximize", "restore", "close",
                                                  "snap_left", "snap_right", "next_monitor", "previous_monitor",
                                                  "fullscreen", "show_desktop"]},
            "name": {"type": "string", "description": "Which window: words from its title or the app's name"}},
            "required": ["action"]},
        "run": window_control,
        "ask": _window_ask,
    },
    {
        "name": "close_app",
        "description": ("Close (quit, kill, exit) a running app on the PC, e.g. 'close Spotify', or list the "
                        "biggest running apps (action=list). force=true only if he says force/it's frozen. "
                        "Asks first. Windows and Hikari itself are never closed."),
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["close", "list"]},
            "name": {"type": "string", "description": "The app, e.g. 'spotify', 'chrome', 'word'"},
            "force": {"type": "boolean"}}},
        "run": close_app,
        "ask": _close_app_ask,
    },
    {
        "name": "pc_power",
        "description": ("The PC's power: sleep, hibernate, restart, shut_down or sign_out (optionally in N "
                        "minutes), lock, or cancel a planned shutdown. This is the whole computer, not Hikari "
                        "(to turn Hikari off use shut_down). Everything but lock and cancel asks first."),
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["sleep", "hibernate", "restart", "shut_down", "sign_out", "lock",
                                                  "cancel"]},
            "minutes": {"type": "integer", "description": "Delay in minutes (default now)"}},
            "required": ["action"]},
        "run": pc_power,
        "ask": _power_ask,
    },
    {
        "name": "wifi_bluetooth",
        "description": ("Turn the PC's Wi-Fi or Bluetooth on or off, or say whether it's on. Turning Wi-Fi off "
                        "asks first (Hikari loses the internet)."),
        "parameters": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["wifi", "bluetooth"]},
            "state": {"type": "string", "enum": ["on", "off", "status"]}},
            "required": ["kind", "state"]},
        "run": radio,
        "ask": _radio_ask,
    },
    {
        "name": "pc_status",
        "description": ("How the PC is doing: battery, CPU, memory, disk space, how long it's been on, and the "
                        "Wi-Fi network. For 'how's my battery', 'how much space is left', 'why is it slow'."),
        "parameters": {"type": "object", "properties": {}},
        "run": system_status,
    },
    {
        "name": "empty_recycle_bin",
        "description": "Empty the Recycle Bin (permanently deletes what's in it). Asks first.",
        "parameters": {"type": "object", "properties": {}},
        "run": empty_recycle_bin,
        "ask": _empty_ask,
    },
    {
        "name": "take_screenshot",
        "description": "Save a screenshot of all his screens to Pictures\\Screenshots.",
        "parameters": {"type": "object", "properties": {}},
        "run": screenshot,
    },
    {
        "name": "manage_apps",
        "description": ("Install, update or uninstall programs on the PC with winget: search first "
                        "(action=search, query='vlc'), tell him what was found, then install with the exact id. "
                        "list_updates says what can be updated; upgrade_all updates everything. Installing, "
                        "updating and uninstalling ask first."),
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["search", "install", "uninstall", "upgrade", "list_updates",
                                                  "upgrade_all"]},
            "query": {"type": "string"},
            "id": {"type": "string", "description": "Exact winget id from a search, e.g. VideoLAN.VLC"}},
            "required": ["action"]},
        "run": manage_apps,
        "ask": _apps_ask,
    },
    {
        "name": "my_permissions",
        "description": ("What Hikari may do on his PC and accounts without asking, what needs his yes first, "
                        "and what's never allowed. For 'what can you control?', 'what do you ask before doing?'."),
        "parameters": {"type": "object", "properties": {}},
        "run": my_permissions,
    },
]
