"""Hands (in projector space) -> desk Events, frame by frame.

  hand_move    every frame: the index fingertip (hover cursor)
  pinch_start / pinch_move / pinch_end   thumb + index together = click and drag (at the pinch point)
  tap          fingertip held still DWELL s (pointing, not pinching): a click without pinching
  fist         all fingers down, held a moment (once per fist)
  open_palm    all five up, held a moment (once per open hand)
  two hands pinching: their pinch_move events carry data={"two_hand": True, "scale", "angle", "cx", "cy"}
               (scale and angle in degrees since both pinches began; cx, cy = midpoint) for zoom/rotate.
Pinch uses two thresholds (start tighter than end) so it doesn't flicker. A hand that drops out for a
moment keeps its pinch; pinch_end comes when it's really gone (Tracks' grace).
hand_move carries data={"dwell": 0..1} while a tap is building (for a progress ring) and "pinch": distance.
"""
import math

from projector.desk.events import make

PINCH_ON, PINCH_OFF = 0.32, 0.45   # thumb-index distance in hand sizes
DWELL, DWELL_R = 0.7, 0.015        # tap: still this long within this radius (projector units)
REARM = 0.04                       # move this far after a tap before the next one
POSE_HOLD = 0.35                   # fist/open palm must hold this long
EDGE = 0.08                        # ignore hands this far outside the projected area
GONE = 0.3                         # a hand missing this long is gone (short drop-outs keep its pinch/state)


class _State:
    def __init__(self, t):
        self.pinching = False
        self.anchor, self.anchor_t, self.tapped = None, t, False
        self.pose, self.pose_t, self.pose_sent = None, t, None
        self.last = None
        self.seen = t


class Gestures:
    def __init__(self, pinch_on=PINCH_ON, pinch_off=PINCH_OFF, dwell=DWELL):
        self.pinch_on, self.pinch_off, self.dwell = pinch_on, pinch_off, dwell
        self.hands = {}
        self.two = None  # (d0, a0) when both hands began pinching

    def update(self, hands, t):
        """hands: [Hand] with ids, projector coords. Returns [Event] for this frame."""
        ev = []
        inside = [h for h in hands if -EDGE <= h.tip[0] <= 1 + EDGE and -EDGE <= h.tip[1] <= 1 + EDGE]
        seen = set()
        for h in inside:
            seen.add(h.id)
            st = self.hands.get(h.id)
            if st is None:
                st = self.hands[h.id] = _State(t)
            st.seen = t
            ev.extend(self._hand(h, st, t))
        # gone: only after GONE s unseen. The hub's GPU hand points skip frames now and then; ending the pinch on
        # every skip made pinch_end/pinch_start flicker and reset taps and poses (Dec 16 "tweaking out").
        for hid in [k for k in self.hands if k not in seen and t - self.hands[k].seen > GONE]:
            st = self.hands.pop(hid)
            if st.pinching and st.last is not None:
                ev.append(make("pinch_end", st.last[0], st.last[1], hid, t))
        ev.extend(self._two_hands(inside, t, ev))
        return ev

    def end_all(self, t):
        """Tracking stopped: end every open pinch now."""
        ev = [make("pinch_end", st.last[0], st.last[1], hid, t) for hid, st in self.hands.items()
              if st.pinching and st.last is not None]
        self.hands, self.two = {}, None
        return ev

    def _hand(self, h, st, t):
        ev = []
        p = h.pinch
        if p is not None:
            if not st.pinching and p < self.pinch_on and h.fingers != 0 and (h.fingers or 0) < 5 and h.index_out:
                st.pinching, st.anchor = True, None
                x, y = h.pinch_point
                ev.append(make("pinch_start", x, y, h.id, t))
            elif st.pinching and p > self.pinch_off:
                st.pinching = False
                x, y = st.last or h.pinch_point
                ev.append(make("pinch_end", x, y, h.id, t))
                st.anchor, st.anchor_t, st.tapped = h.tip, t, True  # no tap where he let go
        if st.pinching:
            x, y = h.pinch_point
            st.last = (x, y)
            ev.append(make("pinch_move", x, y, h.id, t))
            ev.append(make("hand_move", h.tip[0], h.tip[1], h.id, t, {"pinch": p, "pinching": True}))
            return ev
        st.last = h.tip
        dwell = self._dwell(h, st, t)
        ev.append(make("hand_move", h.tip[0], h.tip[1], h.id, t,
                       {"pinch": p, "pinching": False, "dwell": dwell, "fingers": h.fingers}))
        if dwell >= 1.0 and not st.tapped:
            st.tapped = True
            ev.append(make("tap", st.anchor[0], st.anchor[1], h.id, t))
        ev.extend(self._pose(h, st, t))
        return ev

    def _dwell(self, h, st, t):
        """0..1 while the fingertip holds still (pointing pose); 1 = tap."""
        pointing = h.fingers is None or 1 <= h.fingers <= 3
        if st.anchor is None or math.hypot(h.tip[0] - st.anchor[0], h.tip[1] - st.anchor[1]) > (
                REARM if st.tapped else DWELL_R):
            st.anchor, st.anchor_t, st.tapped = h.tip, t, False
            return 0.0
        if not pointing:
            st.anchor_t = t  # the clock starts when he points
            return 0.0
        if st.tapped:
            return 0.0
        return min(1.0, (t - st.anchor_t) / self.dwell)

    def _pose(self, h, st, t):
        pose = "fist" if h.fingers == 0 else "open_palm" if h.fingers == 5 else None
        if pose != st.pose:
            st.pose, st.pose_t = pose, t
            if pose is None:
                st.pose_sent = None
            return []
        if pose and st.pose_sent != pose and t - st.pose_t >= POSE_HOLD:
            st.pose_sent = pose
            x, y = h.palm
            return [make(pose, x, y, h.id, t)]
        return []

    def _two_hands(self, hands, t, ev):
        pinch = [h for h in hands if self.hands.get(h.id) and self.hands[h.id].pinching]
        if len(pinch) < 2:
            self.two = None
            return []
        a, b = sorted(pinch, key=lambda h: h.id)[:2]
        pa, pb = a.pinch_point, b.pinch_point
        d = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        ang = math.degrees(math.atan2(pb[1] - pa[1], pb[0] - pa[0]))
        if self.two is None or self.two[2] != (a.id, b.id):
            self.two = (max(d, 1e-4), ang, (a.id, b.id))
        d0, a0, _ = self.two
        turn = (ang - a0 + 180) % 360 - 180
        data = {"two_hand": True, "scale": d / d0, "angle": turn,
                "cx": (pa[0] + pb[0]) / 2, "cy": (pa[1] + pb[1]) / 2, "other": b.id}
        for e in ev:
            if e.kind == "pinch_move" and e.hand_id in (a.id, b.id):
                e.data = dict(data, other=b.id if e.hand_id == a.id else a.id)
        return []
