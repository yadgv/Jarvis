"""What Hikari just said aloud on the PC, so the room hub's mic hearing it
("I've updated myself to v..." came back as his words) isn't taken as him
talking. Stdlib only."""
import re
import threading
import time
from collections import deque

KEEP_SECONDS = 60
_said = deque(maxlen=30)   # (time.monotonic(), words)
_lock = threading.Lock()


def _words(text):
    return re.findall(r"[a-z0-9']+", (text or "").lower())


def said(text):
    """Note a line Hikari is about to speak on the PC speaker."""
    w = _words(text)
    if w:
        with _lock:
            _said.append((time.monotonic(), w))


def is_echo(heard, seconds=KEEP_SECONDS) -> bool:
    """True when what the hub heard is Hikari's own recent words, not his: at least 3 words, and
    (nearly) all of them run in order inside one line said in the last `seconds`."""
    h = _words(heard)
    if len(h) < 3:
        return False
    now = time.monotonic()
    with _lock:
        recent = [w for t, w in _said if now - t <= seconds]
    for w in recent:
        joined = " " + " ".join(w) + " "
        # Whisper cuts off or mishears the last word ("to V" for "to v2026.12.03-56"): drop it.
        for part in (h, h[:-1]):
            if len(part) >= 3 and " " + " ".join(part) + " " in joined:
                return True
    return False
