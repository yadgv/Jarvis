"""Things going wrong on the room hub right now (mic off, an error), for the OLED's alert screen and
the phone app's banner. A tiny thread-safe store: set(key, text, ttl) and clear(key); active() gives
the live ones, newest first. Python 3.8, stdlib only."""
import threading
import time


class Alerts:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.lock = threading.Lock()
        self.items = {}  # key -> (text, since, until or None)
        self.last_set = 0.0

    def set(self, key, text, ttl=None):
        """Raise (or refresh) an alert. ttl in seconds; None keeps it until clear(key)."""
        now = self.clock()
        with self.lock:
            old = self.items.get(key)
            since = old[1] if old and old[0] == text else now
            self.items[key] = (text, since, now + ttl if ttl else None)
            if not old or old[0] != text:
                self.last_set = now  # a new alert pops up on the screen; a repeat doesn't

    def clear(self, key):
        if key in self.items:
            with self.lock:
                self.items.pop(key, None)

    def active(self):
        """[{"key", "text", "since"}] newest first, expired ones dropped."""
        now = self.clock()
        with self.lock:
            for k in [k for k, v in self.items.items() if v[2] is not None and v[2] <= now]:
                del self.items[k]
            got = sorted(self.items.items(), key=lambda kv: -kv[1][1])
        return [{"key": k, "text": v[0], "since": v[1]} for k, v in got]

    def texts(self):
        return [a["text"] for a in self.active()]

    def newest_at(self):
        return self.last_set


shared = Alerts()
set = shared.set  # noqa: A001  (alerts.set("mic", "Mic off"))
clear = shared.clear
active = shared.active
texts = shared.texts
newest_at = shared.newest_at
