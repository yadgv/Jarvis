"""Power and heat guard for the room hub: run the Nano near its limits, but back off before it browns out.

Every minute it reads the board's 5 V input (INA3221), the hottest thermal zone and new kernel lines about
under-voltage / over-current / throttling (health.py). Then it picks a level:

  full   everything on (MAXN + jetson_clocks from hikari-perf.service, camera at full speed, base.en)
  eco    weak supply (input under 4.75 V, or a new power warning) or hot (75 C+): camera drops to its
         1 fps safe mode, local Whisper uses tiny.en
  cool   very hot (85 C+): eco plus no camera previews; says so once a day

It steps down at once and only steps back up after 15 calm minutes, so it doesn't flap. Each change is a
`power guard:` log line (it reaches the PC log through the hub self-check), and eco/cool sets an alert for
the OLED and phone. Hub code: Python 3.8, stdlib only. Never raises."""
import time

import health

LOW_MV = 4750        # the Nano's 5 V input sagging under this means a weak supply or a thin cable
HOT_C = 75.0
VERY_HOT_C = 85.0
BOOT_S = 5 * 60      # kernel lines from the first minutes after boot are setup chatter, not alarms
# Only real alarms count. health.POWER_WORDS also has bare "soctherm"/"throttl", which match the Nano's
# normal boot lines (soctherm thermtrip/throttle-cfg setup) and put the hub in eco on every boot.
ALARM_WORDS = ("under-voltage", "undervoltage", "over-current", "overcurrent", "oc alarm", "brownout",
               "power budget", "throttling enabled", "throttled")
CALM_S = 15 * 60     # calm this long before stepping back up
SAY_EVERY_S = 24 * 3600
LEVELS = ("full", "eco", "cool")


def hottest(temps):
    """The hottest real zone in C (skips the PMIC's fixed 100 C reading and junk)."""
    vals = [v for k, v in (temps or {}).items() if "pmic" not in k.lower() and isinstance(v, (int, float))
            and -20 < v < 120]
    return max(vals) if vals else None


def current_limit_only(events):
    """True when every line is the SoC's own "soctherm: OC ALARM": the Nano's built-in current limiter
    briefly slowing the CPU/GPU on a load peak (GPU poses + wall video at MAXN). It's protection working,
    not a failing supply (Dec 21: hundreds an evening on a strong supply, none with the camera idle)."""
    return bool(events) and all("oc alarm" in str(e).lower() for e in events)


def quiet_reason(why):
    """A level change that needs no OLED/phone warning (eco for the current limiter only)."""
    return "oc alarm" in str(why or "").lower()


def want(reading, new_events):
    """The level a reading asks for, and why. reading: {"mV": ..., "temps": {...}}."""
    t = hottest(reading.get("temps"))
    try:
        mv = int(reading.get("mV") or 0)
    except (TypeError, ValueError):
        mv = 0
    if t is not None and t >= VERY_HOT_C:
        return "cool", "{:.0f} C".format(t)
    if new_events:
        return "eco", "power warning: " + new_events[-1][:80]
    if 0 < mv < LOW_MV:
        return "eco", "input {:.2f} V".format(mv / 1000.0)
    if t is not None and t >= HOT_C:
        return "eco", "{:.0f} C".format(t)
    return "full", ""


def alarms(kern):
    """The last few kernel lines that are real power alarms (not boot-time setup lines)."""
    return health._grep(kern or "", ALARM_WORDS, 4)


class Guard:
    """apply(level, why) is the hub's hook: it changes the camera and Whisper size. read() and
    clock are swappable for tests."""

    def __init__(self, apply, log=print, alert=None, say=None, read=None, clock=time.time):
        self.apply, self.log, self.alert, self.say = apply, log, alert, say
        self.read, self.clock = read or self._read, clock
        self.level, self.why = "full", ""
        self.calm_since = None
        self.seen = set()
        self.said_at = -1e18
        self.last = {}

    @staticmethod
    def _read():
        p = health.power() or {}
        try:
            up = float(open("/proc/uptime").read().split()[0])
        except (OSError, ValueError, IndexError):
            up = BOOT_S
        kern = "" if up < BOOT_S else health._run(
            ["journalctl", "-k", "--since", "3 minutes ago", "--no-pager", "-q"], 6)
        return {"mV": p.get("mV"), "temps": health.temps(),
                "events": alarms(kern)}

    def tick(self):
        try:
            r = self.read()
            self.last = r
            events = r.get("events") or []
            new = [e for e in events if e not in self.seen]
            self.seen.update(new)
            if len(self.seen) > 500:  # journalctl only looks 3 minutes back: older lines needn't be kept
                self.seen = set(events)
            level, why = want(r, new)
            now = self.clock()
            if LEVELS.index(level) > LEVELS.index(self.level):
                self._set(level, why)
                self.calm_since = None
            elif LEVELS.index(level) < LEVELS.index(self.level):
                self.calm_since = self.calm_since or now
                if now - self.calm_since >= CALM_S:
                    self._set(level, "calm for 15 min")
                    self.calm_since = None
            else:
                self.calm_since = None
        except Exception as e:  # the guard must never take the hub down
            self.log("power guard: check failed: {}: {}".format(type(e).__name__, e))
        return self.level

    def _set(self, level, why):
        self.log("power guard: {} -> {} ({})".format(self.level, level, why))
        self.level, self.why = level, why
        try:
            self.apply(level, why)
        except Exception as e:
            self.log("power guard: apply failed: {}: {}".format(type(e).__name__, e))
        if self.alert:
            self.alert(level, why)
        if level == "cool" and self.say and self.clock() - self.said_at > SAY_EVERY_S:
            self.said_at = self.clock()
            self.say("Sir, I'm running hot ({}), so I've slowed the camera down. A fan or more air would help."
                     .format(why))

    def status(self):
        """For 'how are you holding up' / the Stats page."""
        t = hottest((self.last or {}).get("temps"))
        heat = " The hottest part is {:.0f} C.".format(t) if t is not None else ""
        if self.level == "full":
            return "Running at full power, sir." + heat
        return "I'm in {} mode, sir: {}.{}".format("power-saving" if self.level == "eco" else "cool-down", self.why, heat)
