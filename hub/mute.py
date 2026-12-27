"""Mute for the room hub: he stops listening (no wake word, nothing sent anywhere) until unmuted.

Ways in and out:
- a push button on the Nano's header (HUB_MUTE_GPIO, a sysfs GPIO number): each press toggles;
- saying or typing "mute" / "stop listening" ("... for 20 minutes") and "unmute" / "start listening"
  (typed from the phone app or Telegram: once muted, he can't hear the spoken "unmute");
- a timer, when one was given.
He still speaks on his own (reminders, prayer times) while muted. The state survives a restart.

Button wiring (Jetson Nano 40-pin header): one leg to pin 7 (gpio216), the other to pin 17 (3.3 V),
and a 10k resistor from pin 7 to a GND pin (6, 9, 14...) so it reads 0 when not pressed. Then put
HUB_MUTE_GPIO=216 in ~/.jarvis-hub/keys.env. Python 3.8, stdlib only.
"""
import json
import os
import re
import threading
import time

MUTE = re.compile(r"^(?:please )?(?:mute(?: yourself)?|go on mute|stop listening|don'?t listen|"
                  r"privacy mode|mic off|turn (?:your|the) mic(?:rophone)? off)"
                  r"(?: (?:for )?(\d+|an?|one|half an?) ?(minutes?|mins?|hours?|hrs?))?(?: please)?$")
UNMUTE = re.compile(r"^(?:please )?(?:unmute(?: yourself)?|start listening|listen again|you can listen(?: again)?|"
                    r"mic on|turn (?:your|the) mic(?:rophone)? (?:back )?on)(?: please)?$")

ASKED = re.compile(r"^(?:hey |hi )?(?:hikari |nour )?(?:are you|is (?:the|your) mic(?:rophone)?|"
                   r"are you (?:still|currently)|is (?:the|your) mic(?:rophone)? still) "
                   r"(?:muted|on mute|listening|on|off)(?: (?:right )?now)?(?: hikari)?$")


def _clean(text):
    t = re.sub(r"[^a-z0-9' ]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", t).strip()


def command(text):
    """("mute", seconds or None) / ("unmute", None) for a mute request, else None."""
    t = _clean(text)
    if UNMUTE.match(t):
        return ("unmute", None)
    m = MUTE.match(t)
    if not m:
        return None
    n, unit = m.group(1), m.group(2)
    if not unit:
        return ("mute", None)
    num = 0.5 if n.startswith("half") else 1 if n in ("a", "an", "one") else int(n)
    return ("mute", num * (3600 if unit.startswith("h") else 60))


class Mute:
    def __init__(self, path, on_change=None, clock=time.time, log=None):
        self.path, self.on_change, self.clock, self.log = path, on_change, clock, log
        self.button_off = False  # the button looked loose (pressing itself): ignored until a restart
        self.lock = threading.Lock()
        self.until = None  # None = not muted; 0 = until unmuted; else a time
        try:
            with open(path) as f:
                self.until = json.load(f).get("until")
        except (OSError, ValueError, AttributeError):
            pass

    def active(self):
        with self.lock:
            if self.until and self.clock() >= self.until:
                self.until = None  # the timer ran out
                self._save()
                changed = True
            else:
                changed = False
        if changed and self.on_change:
            self.on_change(False)
        return self.until is not None

    def set(self, on, seconds=None, why=""):
        """why ("button", "voice", "wave", "phone"...) goes in the log, so a mute nobody asked for can be traced."""
        with self.lock:
            self.until = (self.clock() + seconds if seconds else 0) if on else None
            self._save()
        if self.log:
            self.log("mute: {} ({})".format("on" if on else "off", why or "?"))
        if self.on_change:
            self.on_change(on)

    def toggle(self, why=""):
        self.set(not self.active(), why=why)
        return self.active()

    def _save(self):
        try:
            if self.until is None:
                if os.path.exists(self.path):
                    os.remove(self.path)
            else:
                with open(self.path, "w") as f:
                    json.dump({"until": self.until}, f)
        except OSError:
            pass

    def handle(self, text, why="voice"):
        """The spoken reply if text was a mute/unmute request, else None."""
        got = command(text)
        if not got:
            return self.status() if ASKED.match(_clean(text)) else None
        what, secs = got
        if what == "unmute":
            was = self.active()
            self.set(False, why=why)
            return "Listening again, sir." if was else "I'm already listening, sir."
        self.set(True, secs, why=why + ": " + _clean(text))
        if secs:
            mins = int(round(secs / 60.0))
            span = "{} minutes".format(mins) if mins < 60 or mins % 60 else \
                "an hour" if mins == 60 else "{} hours".format(mins // 60)
            return "Muted for {}, sir.".format(span)
        return "Muted, sir. Press my button, or tell me unmute from your phone."

    def status(self):
        """The true answer to "are you muted?" (the chat brain made one up while he was muted, Dec 27)."""
        if not self.active():
            return "I'm not muted, sir. I'm listening."
        if self.until:
            left = max(1, int(round((self.until - self.clock()) / 60.0)))
            return "I'm muted for another {} minute{}, sir. Say unmute from your phone to end it.".format(
                left, "" if left == 1 else "s")
        return "I'm muted, sir. Press my button, or tell me unmute from your phone."

    HOLD = 3          # reads in a row (0.15 s) that must agree before a press or release counts
    LOOSE_PRESSES, LOOSE_WINDOW = 4, 30.0  # this many "presses" this fast = a floating / loose wire

    def watch_button(self, gpio, log=print, poll=0.05, on_press=None, read=None, sleep=time.sleep, loops=None):
        """Toggle on each press of a button on sysfs GPIO <gpio> (reads 1 while pressed). Runs forever.
        on_press(muted) runs after each press (he says "Muted" / "Listening").
        Dec 11: it muted on its own. A pin with no pull-down resistor (or a loose one) floats and reads
        random 1s, and one 50 ms blip was a press. Now a press must hold HOLD reads, after a held release;
        a pin that starts pressed is ignored until it reads released; and LOOSE_PRESSES presses inside
        LOOSE_WINDOW mean the wiring is loose: the button is switched off (and an unwanted mute undone)."""
        path = "/sys/class/gpio/gpio{}/value".format(gpio)
        if read is None:
            try:
                if not os.path.exists(path):
                    with open("/sys/class/gpio/export", "w") as f:  # needs the gpio group (JetPack's udev rule)
                        f.write(str(gpio))
                    time.sleep(0.2)
                with open("/sys/class/gpio/gpio{}/direction".format(gpio), "w") as f:
                    f.write("in")
            except OSError as e:
                if not os.path.exists(path):
                    log("mute button: can't use GPIO {} ({})".format(gpio, e))
                    return
            log("mute button on GPIO {}".format(gpio))

            def read():
                with open(path) as f:
                    return f.read().strip() == "1"
        state, run, presses, armed = None, 0, [], False  # armed: a held release was seen (not stuck pressed)
        n = 0
        while loops is None or n < loops:
            n += 1
            try:
                down = read()
            except OSError:
                sleep(1)
                continue
            if down == state:
                run = 0
            else:
                run += 1
                if run >= self.HOLD:  # held long enough: a real change
                    state, run = down, 0
                    if not down:
                        armed = True
                    elif armed:
                        now = self.clock()
                        presses = [t for t in presses if now - t < self.LOOSE_WINDOW] + [now]
                        if len(presses) >= self.LOOSE_PRESSES:
                            self.button_off = True
                            log("mute button: {} presses in {:.0f}s, the wire looks loose (needs the 10k resistor "
                                "from pin 7 to GND). Button off until restart.".format(len(presses), self.LOOSE_WINDOW))
                            if self.active():
                                self.set(False, why="loose button")
                            return
                        on = self.toggle(why="button")
                        log("mute button: {}".format("muted" if on else "unmuted"))
                        if on_press:
                            on_press(on)
            sleep(poll)
