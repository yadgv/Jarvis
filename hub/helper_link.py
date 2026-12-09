"""The second Jetson Nano ("helper"), seen from the main room hub.

Two Nano 2GB boards can't pool into one bigger brain (each has its own 2 GB; splitting a model over
the network is slower than one board), so the helper takes jobs off the main hub instead:
  - a small local language model (llama.cpp): answers when the internet is down or every free brain fails
  - local speech-to-text (Whisper base.en): hears him when Groq is rate-limited or offline,
    so the main hub doesn't load its own model
  - standby: if the main hub dies, the helper answers his Telegram messages (hub/helper_node.py)

Found on the network by UDP broadcast (or HUB_HELPER=<address> in keys.env), paired once with a
random token (the helper keeps the first hub that pairs). Every 30 s the hub says hello, hands over
the free keys (never Claude) and gets the helper's health. A dead helper is skipped: everything
works as before without it. Python 3.8 (the Nanos)."""
import json
import os
import re
import secrets
import socket
import subprocess
import time

import requests

import free_brains

PORT = 47335            # helper's HTTP API
DISCOVER_PORT = 47334   # UDP: PROBE -> {"hikari-helper": 1, "port": PORT, "name": ...}
PROBE = b"hikari-helper?"
HELLO_EVERY = 30
FRESH = 90              # helper counts as up for this long after a good hello
SHARED_KEYS = free_brains.KEY_NAMES + ("TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_IDS", "GOVEE_API_KEY")
ASK = re.compile(r"\b(?:helper|second|other|2nd) (?:nano|jetson|brain|board)\b|\bhow(?:'s| is) (?:the |your )?helper\b|"
                 r"\bis (?:the |your )?helper (?:on|up|working|alive|online)\b")


def broadcast_addrs():
    """Every IPv4 broadcast address on this board (Wi-Fi, the cable to the helper), then the global one."""
    out = []
    try:
        text = subprocess.run(["ip", "-4", "-o", "addr", "show"], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=3).stdout.decode()
        out = re.findall(r"\bbrd (\d+\.\d+\.\d+\.\d+)", text)
    except (OSError, subprocess.SubprocessError):
        pass
    return [a for a in dict.fromkeys(out) if not a.startswith("127.")] + ["255.255.255.255"]


def discover(timeout=1.5, addrs=None):
    """The helper's address, or None."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.settimeout(timeout)
        for a in addrs or broadcast_addrs():
            try:
                s.sendto(PROBE, (a, DISCOVER_PORT))
            except OSError:
                pass
        end = time.time() + timeout
        while time.time() < end:
            try:
                data, (ip, _) = s.recvfrom(512)
            except (socket.timeout, OSError):
                return None
            try:
                if json.loads(data.decode()).get("hikari-helper"):
                    return ip
            except (ValueError, AttributeError):
                continue
    finally:
        s.close()
    return None


class Helper:
    def __init__(self, path, log=print, get_keys=dict, pc_up=lambda: False):
        self.path, self.log, self.get_keys, self.pc_up = path, log, get_keys, pc_up
        self.state = self._load()
        self.health = {}
        self.seen = 0.0
        self.down_until = 0.0
        self.said = None

    def _load(self):
        try:
            with open(self.path) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.state, f)
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)

    def host(self):
        return os.getenv("HUB_HELPER") or self.get_keys().get("HUB_HELPER") or self.state.get("host")

    def up(self, now=None):
        now = now or time.time()
        return now - self.seen < FRESH and now >= self.down_until

    def can(self, what):
        return self.up() and bool(self.health.get(what))

    def _url(self, path, host=None):
        return "http://{}:{}{}".format(host or self.host(), PORT, path)

    def _post(self, path, timeout, host=None, **kw):
        headers = kw.pop("headers", {})
        headers["X-Hikari-Token"] = self.state.get("token", "")
        return requests.post(self._url(path, host), timeout=timeout, headers=headers, **kw)

    def _tell(self, msg):
        if msg != self.said:  # each change once, not every 30 s
            self.said = msg
            self.log(msg)

    def _pair(self, host):
        token = self.state.get("token") or secrets.token_hex(16)
        r = requests.post(self._url("/pair", host), json={"token": token}, timeout=(3, 5))
        if r.status_code == 403:
            self._tell("helper Nano at {} is paired with another hub (on it: rm ~/.jarvis-helper/token)".format(host))
            return False
        r.raise_for_status()
        self.state.update(host=host, token=token)
        self._save()
        return True

    def contact(self):
        """Say hello (pairing or finding it first if needed). True if the helper answered."""
        host = self.host()
        for attempt in (0, 1):
            if not host or attempt:
                found = discover()
                if not found or found == host:
                    break
                host = found
            try:
                if not self.state.get("token") or self.state.get("host") != host:
                    if not self._pair(host):
                        return False
                keys = self.get_keys()
                r = self._post("/hello", (3, 5), host=host,
                               json={"keys": {k: keys[k] for k in SHARED_KEYS if keys.get(k)}, "pc_up": bool(self.pc_up())})
                if r.status_code == 403:  # helper was reset: pair again next time
                    self.state.pop("token", None)
                    continue
                r.raise_for_status()
                self.health, self.seen = r.json(), time.time()
                self._tell("helper Nano up at {}: brain {}, speech-to-text {}".format(
                    host, "on" if self.health.get("llm") else "off", "on" if self.health.get("stt") else "off"))
                return True
            except (requests.RequestException, ValueError) as e:
                self._tell("helper Nano not answering ({})".format(type(e).__name__))
        return False

    def loop(self, sleep=time.sleep):
        while True:
            try:
                self.contact()
            except Exception as e:  # noqa: BLE001  (never let the helper take the hub down)
                self.log("helper: {}".format(e))
            sleep(HELLO_EVERY)

    def _failed(self, what, e):
        self.log("helper {} failed: {}".format(what, e))
        self.down_until = time.time() + 60

    def think(self, messages):
        """The helper's local model's reply, or None."""
        if not self.can("llm"):
            return None
        try:
            r = self._post("/think", (3, 90), json={"messages": messages[-6:]})
            r.raise_for_status()
            return (r.json().get("reply") or "").strip() or None
        except (requests.RequestException, ValueError) as e:
            self._failed("brain", e)
            return None

    def complete(self, system, user, max_tokens=400):
        """The helper's local model on one background job (mind.py): text, or None."""
        if not self.can("llm"):
            return None
        try:
            r = self._post("/mind", (3, 180), json={"system": system, "user": user, "max_tokens": max_tokens})
            if r.status_code == 404:  # an older helper: no /mind yet (it updates itself nightly)
                return None
            r.raise_for_status()
            return (r.json().get("reply") or "").strip() or None
        except (requests.RequestException, ValueError) as e:
            self._failed("mind", e)
            return None

    def stt(self, wav):
        """What he said (text, maybe ''), or None if the helper couldn't do it."""
        if not self.can("stt"):
            return None
        try:
            r = self._post("/stt", (3, 25), data=wav, headers={"Content-Type": "audio/wav"})
            r.raise_for_status()
            return (r.json().get("text") or "").strip()
        except (requests.RequestException, ValueError) as e:
            self._failed("speech-to-text", e)
            return None

    def summary(self):
        """For the phone's Stats page."""
        if not self.host():
            return None
        h = self.health
        return {"up": self.up(), "llm": bool(h.get("llm")), "stt": bool(h.get("stt")), "model": h.get("model"),
                "temp_c": h.get("temp_c"), "mem_pct": h.get("mem_pct"), "load": h.get("load")}

    def describe(self):
        if not self.host():
            return ("There's no helper Nano yet, sir. Set up the second Nano with hub/install_helper.sh "
                    "and plug it in; I'll find it.")
        if not self.up():
            return "The helper Nano isn't answering, sir. I'm managing on my own."
        h = self.health
        jobs = [j for j, on in (("a local brain for when the internet is out", h.get("llm")),
                                ("speech-to-text", h.get("stt"))) if on]
        temp = " It's at {:.0f} degrees.".format(h["temp_c"]) if h.get("temp_c") else ""
        return "The helper Nano is up, sir, running {}.{}".format(
            " and ".join(jobs) or "standby only (its brain and hearing aren't ready)", temp)
