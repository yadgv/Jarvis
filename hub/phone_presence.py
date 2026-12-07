"""Is Ziad home? Worked out from his iPhone, which he always has on him.

iPhones can't be tracked by Bluetooth signal strength (random addresses), so the hub uses:
  1. Shortcuts automations "When I arrive Home" / "When I leave Home" that POST to
     /presence on the phone API (hub/PHONE.md, step 5). The main signal.
  2. The phone on the home Wi-Fi: PHONE_IP (and/or PHONE_MAC) in keys.env, pinged every
     minute. Seeing it means home. Not seeing it means little (a sleeping iPhone skips pings),
     so silence only counts as away when no arrive/leave Shortcut has ever reported in.
  3. A request from the phone's web app or Shortcut over the home Wi-Fi (not Tailscale).
  4. Him saying "I'm home" / "I'm leaving" (the routines).

Not known (nothing set up yet) = treated as home, so the hub keeps answering as before.
HUB_PHONE_GATE=0 in keys.env turns the "only answer when he's home" part off.
Runs on Python 3.8 (the Nano), stdlib only."""
import ipaddress
import json
import os
import re
import subprocess
import threading
import time

TAILSCALE = ipaddress.ip_network("100.64.0.0/10")
CHECK_EVERY = 60  # seconds between Wi-Fi checks
REJOIN_GAP = 600  # after he's marked away, the phone must be off the Wi-Fi this long before a sighting counts
SAID_HOME = r"\b(?:i'?m|i am|im) (?:home|back)\b|\bdad(?:dy|die)?(?:'?s| is) (?:home|back)\b|\bdaddies home\b"


def _env_min(keys, name, default):
    try:
        return float((keys or {}).get(name) or os.getenv(name) or default) * 60
    except (TypeError, ValueError):
        return default * 60


def home_lan(ip):
    """A home-network address (not Tailscale, not this box): a phone request from it means he's home."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_private and not a.is_loopback and a not in TAILSCALE


def _clock(t):
    return time.strftime("%I:%M %p", time.localtime(t)).lstrip("0")


def neigh_state(ip, mac=None, run=subprocess.run):
    """("REACHABLE"/"STALE"/..., ip) for the phone from `ip neigh`; finds the IP by MAC if needed."""
    try:
        out = run(["ip", "neigh", "show"], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return None, ip
    for line in out.splitlines():
        parts = line.split()
        if not parts:
            continue
        hit = (ip and parts[0] == ip) or (mac and mac.lower() in line.lower())
        if hit:
            return parts[-1].upper(), parts[0]
    return None, ip


def phone_on_wifi(ip, mac=None, run=subprocess.run):
    """True if the phone answers on the home Wi-Fi right now (ping, or an ARP reply to it)."""
    if not ip and mac:
        _, ip = neigh_state(None, mac, run)
    if not ip:
        return False
    try:
        if run(["ping", "-c", "1", "-W", "1", ip], capture_output=True, timeout=4).returncode == 0:
            return True
    except Exception:
        pass
    state, _ = neigh_state(ip, mac, run)  # iPhones often ignore ping but still answer ARP
    return state in ("REACHABLE", "DELAY", "PROBE")


class PhonePresence:
    def __init__(self, folder, keys=dict, log=print, on_change=None):
        self.path = os.path.join(folder, "phone_presence.json")
        self.keys, self.log, self.on_change = keys, log, on_change
        self.lock = threading.Lock()
        self.s = {}
        try:
            with open(self.path) as f:
                self.s = json.load(f) or {}
        except (OSError, ValueError):
            pass

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w") as f:
                json.dump(self.s, f)
        except OSError as e:
            self.log("phone presence: couldn't save: {}".format(e))

    def report(self, state, via, now=None):
        """He's "home" or "away" (via: shortcut, wifi, phone, voice). True if it changed."""
        now = time.time() if now is None else now
        if state not in ("home", "away"):
            return False
        with self.lock:
            if via == "shortcut":
                self.s["shortcut"] = True
            old = self.s.get("state")
            if state == "away" and via != "wifi":
                self.s["gap_ok"] = False  # Wi-Fi can't undo this until the phone has really left
            if old == state:
                return False
            was = self.s.get("since")
            self.s.update(state=state, since=now, via=via)
            self._save()
        self.log("phone presence: {} (via {})".format(state, via))
        if self.on_change:
            try:
                self.on_change(state, via, (now - was) if (was and old) else None)
            except Exception as e:
                self.log("phone presence: on_change failed: {}".format(e))
        return True

    def seen_on_wifi(self, now=None, via="wifi"):
        now = time.time() if now is None else now
        with self.lock:
            self.s["wifi_seen"] = now
            back = self.s.get("state") != "home" and (via != "wifi" or self.s.get("state") is None
                                                       or self.s.get("gap_ok", True))
        if back:
            self.report("home", via, now)

    def phone_request(self, ip, now=None):
        """The phone's web app / Shortcut asked something: from the home Wi-Fi = he's home (at once:
        he's using it, so it isn't just the phone lingering on the Wi-Fi as he drives off)."""
        if home_lan(ip):
            self.seen_on_wifi(now, via="phone")

    def check(self, now=None, run=subprocess.run):
        """One Wi-Fi look (the loop calls this every minute)."""
        now = time.time() if now is None else now
        keys = self.keys() or {}
        ip, mac = str(keys.get("PHONE_IP") or "").strip(), str(keys.get("PHONE_MAC") or "").strip()
        if not ip and not mac:
            return None
        if phone_on_wifi(ip, mac, run):
            self.seen_on_wifi(now)
            return True
        seen = self.s.get("wifi_seen")
        gone = None if seen is None else now - seen
        if gone is not None and gone >= REJOIN_GAP and not self.s.get("gap_ok", True):
            with self.lock:
                self.s["gap_ok"] = True
                self._save()
        # Wi-Fi alone (no arrive/leave Shortcut): long silence = out
        if (not self.s.get("shortcut") and self.s.get("state") != "away" and gone is not None
                and gone >= _env_min(keys, "HUB_PHONE_AWAY_MIN", 90)):
            self.report("away", "wifi", now)
        return False

    def loop(self):
        while True:
            try:
                self.check()
            except Exception as e:
                self.log("phone presence check failed: {}".format(e))
            time.sleep(CHECK_EVERY)

    def state(self):
        """"home", "away", or None (never set up / never heard)."""
        return self.s.get("state")

    def away(self):
        """True only when it's known he's out."""
        return self.state() == "away"

    def gate(self):
        """Should the hub stay quiet in the room? (he's out and the gate isn't turned off)"""
        return self.away() and str((self.keys() or {}).get("HUB_PHONE_GATE") or os.getenv("HUB_PHONE_GATE")
                                   or "1") != "0"

    def note(self, now=None):
        """A line for the model's prompt: where he is."""
        st, since = self.state(), self.s.get("since")
        if not st or not since:
            return ""
        if st == "home":
            return " He's home (got home at {}).".format(_clock(since))
        return " He's out, not at home (left at {}); he's talking to you from his phone.".format(_clock(since))

    def status(self, now=None):
        now = time.time() if now is None else now
        st = self.state()
        if not st:
            return None
        seen = self.s.get("wifi_seen")
        return {"state": st, "via": self.s.get("via"), "for_s": int(now - (self.s.get("since") or now)),
                "wifi_seen_s": int(now - seen) if seen else None}


def said_home(text):
    return bool(text and re.search(SAID_HOME, text.lower()))
