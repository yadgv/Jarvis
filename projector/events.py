"""Projector input events and a small thread-safe bus.

A hand tracker (projector/desk/) turns camera frames into Events in
projector space (x, y normalized 0..1, after calibration) and calls post()
from its own thread. The display drains the queue every frame and hands each
event to the scene on the display thread, so scene objects never need locks.
"""
import queue
import time
from dataclasses import dataclass, field

KINDS = ("hand_move", "pinch_start", "pinch_move", "pinch_end", "tap", "fist", "open_palm")

_queue = queue.Queue(maxsize=600)
_listeners = []


@dataclass
class Event:
    kind: str
    x: float
    y: float
    hand_id: int = 0
    t: float = None
    data: dict = field(default=None)

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"unknown event kind {self.kind!r}; one of {KINDS}")
        self.x = min(1.0, max(0.0, float(self.x)))
        self.y = min(1.0, max(0.0, float(self.y)))
        if self.t is None:
            self.t = time.time()
        if self.data is None:
            self.data = {}


def post(event: Event) -> None:
    """Queue an event for the display (any thread). Drops the oldest when full."""
    while True:
        try:
            _queue.put_nowait(event)
            return
        except queue.Full:
            try:
                _queue.get_nowait()
            except queue.Empty:
                pass


def drain(limit: int = 200) -> list:
    """Everything queued so far (display thread). hand_move bursts are merged
    to the newest per hand so a slow frame doesn't replay stale motion."""
    out = []
    for _ in range(limit):
        try:
            out.append(_queue.get_nowait())
        except queue.Empty:
            break
    merged, last_move = [], {}
    for ev in out:
        if ev.kind == "hand_move":
            if ev.hand_id in last_move:
                merged[last_move[ev.hand_id]] = None
            last_move[ev.hand_id] = len(merged)
        else:
            last_move.pop(ev.hand_id, None)
        merged.append(ev)
    events = [e for e in merged if e is not None]
    for ev in events:
        for fn in list(_listeners):
            try:
                fn(ev)
            except Exception as e:
                print(f"[projector] event listener failed: {e}")
    return events


def subscribe(fn) -> None:
    """fn(event) for every event, called on the display thread."""
    if fn not in _listeners:
        _listeners.append(fn)


def unsubscribe(fn) -> None:
    if fn in _listeners:
        _listeners.remove(fn)


def clear() -> None:
    while True:
        try:
            _queue.get_nowait()
        except queue.Empty:
            return
