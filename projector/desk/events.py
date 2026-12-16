"""The desk's link to the projector core's events (projector/events.py, owned by the core).

Event(kind, x, y, hand_id=0, t=None, data=None): x, y are 0..1 in PROJECTOR space (after the camera
homography). Kinds: hand_move, pinch_start, pinch_move, pinch_end, tap, fist, open_palm.
Two-hand pinch zoom/rotate rides on pinch_move: data={"two_hand": True, "scale", "angle", "cx", "cy"}.
If the core isn't installed yet, a local copy of the same type is used and post() goes nowhere.
"""
import time

KINDS = ("hand_move", "pinch_start", "pinch_move", "pinch_end", "tap", "fist", "open_palm")

try:  # the real one (projector core)
    from projector.events import Event  # noqa: F401
except Exception:  # core not there yet: same shape
    from dataclasses import dataclass
    from typing import Any, Optional

    @dataclass
    class Event:
        kind: str
        x: float
        y: float
        hand_id: int = 0
        t: Optional[float] = None
        data: Any = None


def make(kind, x, y, hand_id=0, t=None, data=None):
    """An Event, built by keyword so it fits the core's type whatever its field order."""
    return Event(kind=kind, x=float(x), y=float(y), hand_id=int(hand_id),
                 t=time.monotonic() if t is None else t, data=data)


def post(ev):
    """Hand an event to the projector core (thread-safe there). False if the core isn't installed."""
    try:
        from projector import events as core
    except Exception:
        return False
    fn = getattr(core, "post", None)
    if fn is None:
        return False
    fn(ev)
    return True
