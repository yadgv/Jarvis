"""Notices the network coming back (the cable between the two Nanos, or the Wi-Fi behind it).

After a drop, everything that failed meanwhile keeps resting on its own timer: the other Nano 30 s, the free
brains 1 min, the Fish voice up to 10 min (robot voice). So the hub stayed half broken after the cable was
back in (Dec 21). This looks at the cable every 2 s and the internet every 10 s; once a drop is over and the
other end really answers, on_back(seconds) clears those rests. on_down() runs once when a drop starts. Python 3.8, stdlib only."""
import time

EVERY = 2.0         # seconds between looks at the cable (reads one small file)
PROBE_EVERY = 10.0  # seconds between internet checks while all is well
STUCK = 60.0        # cable in but nothing answers for this long: say so in the log, once


def carrier(iface="eth0"):
    """Is a live cable plugged in? True / False; None when the board has no such port (or it's off)."""
    try:
        with open("/sys/class/net/{}/carrier".format(iface)) as f:
            return f.read().strip() == "1"
    except OSError:  # no port, or the interface is down
        return None


class NetWatch:
    """step() is one look. reachable(): does the far end answer (internet, and the other Nano)?"""

    def __init__(self, reachable, on_back, log=print, link=carrier, on_down=None):
        self.reachable, self.on_back, self.log, self.link = reachable, on_back, log, link
        self.on_down = on_down or (lambda: None)
        self.down_at = None     # when the drop started; None = all fine
        self.plugged_at = None  # when the cable was back during this drop
        self.probed_at = 0.0
        self.told = False

    def step(self, now=None):
        now = time.time() if now is None else now
        cable = self.link()
        if cable is False:
            if self.down_at is None:
                self.down_at = now
                self.log("network: cable unplugged")
                self.on_down()
            self.plugged_at, self.told = None, False
            return
        if self.down_at is None:
            if now - self.probed_at < PROBE_EVERY:
                return
            self.probed_at = now
            if self.reachable():
                return
            self.down_at = now
            self.log("network: no answer from the other end{}".format(" (cable is in)" if cable else ""))
            self.on_down()
        if self.plugged_at is None:
            self.plugged_at = now
        if self.reachable():
            gone, self.down_at, self.plugged_at, self.told = now - self.down_at, None, None, False
            self.probed_at = now
            self.log("network: back after {:.0f}s".format(gone))
            self.on_back(gone)
        elif not self.told and now - self.plugged_at >= STUCK:
            self.told = True
            self.log("network: still nothing {:.0f}s after the cable went in".format(now - self.plugged_at))

    def loop(self, sleep=time.sleep):
        while True:
            try:
                self.step()
            except Exception as e:  # never let the watcher take the hub down
                self.log("network watch: {}: {}".format(type(e).__name__, e))
            sleep(EVERY)
