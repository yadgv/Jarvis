"""Notices a microphone that stopped working while Hikari runs (PC and room hub).

Two different failures (Issues and fix plan A1/A2):
  - "dead": the mic sends pure digital zeros for a minute (muted, unplugged, driver gone,
    Windows privacy block). Never happens in a real room, so act at once.
  - "deaf": he was woken but what he heard came back empty or as Whisper's silence
    junk ("you", ".") several times in a row. A quiet room alone can't trigger this,
    because it only counts turns where he actually woke up.
Each check returns the problem's name when it should act; speaking about it is
limited to once an hour per kind (should_say). Python 3.8, stdlib only.
"""
import re
import time

DEAD_SECONDS = 60.0   # pure zeros for this long: the device or driver is gone
# Loudest sample (int16) at or below this = silence. Dec 10: after a driver crash the PC mic sent
# +-1 dither, not pure zeros ("background noise 0"), so "any non-zero sample" called it working
# and Hikari heard nothing for hours. A real room peaks well above this every few seconds.
NEAR_SILENT = 8
DEAF_TURNS = 4        # woken turns in a row that heard nothing usable
SAY_EVERY = 3600.0    # tell him at most once an hour per kind
# Dec 16 log: a quiet room on the Intel mic array (noise 5) peaks under NEAR_SILENT, so "dead" fired
# every minute (3,849 times) and the stream was reopened each time though the mic test heard it fine.
# Each false alarm doubles the wait, up to this; real speech puts it back to a minute.
DEAD_MAX_SECONDS = 1800.0

# What Whisper "hears" in silence or hum.
_JUNK = {"", "you", "thank you.", "thanks for watching", "thanks for watching!", "thank you for watching",
         "bye", "bye.", "subtitles by the amara.org community"}

SAY = {
    "dead": "Sir, my microphone is sending pure silence. I've tried resetting it; if this keeps up, "
            "check it's plugged in and not muted.",
    "deaf": "Sir, I keep hearing nothing when you talk to me. My microphone may be muted or turned down.",
}


def is_junk(text):
    t = (text or "").strip().lower()
    return t in _JUNK or not re.search(r"\w", t)


class MicHealth:
    def __init__(self, dead_seconds=DEAD_SECONDS, deaf_turns=DEAF_TURNS, say_every=SAY_EVERY, clock=time.time):
        self.dead_seconds, self.deaf_turns, self.say_every, self.clock = dead_seconds, deaf_turns, say_every, clock
        self.base_dead = dead_seconds
        self.zero_seconds, self.empty_turns, self.said = 0.0, 0, {}

    def false_alarm(self):
        """The mic test heard the mic after a "dead": just a quiet room. Wait longer next time."""
        self.dead_seconds = min(DEAD_MAX_SECONDS, self.dead_seconds * 2)

    def chunk(self, peak, seconds):
        """Every mic chunk: its loudest sample. "dead" once a minute of pure zeros has passed."""
        if peak:
            self.zero_seconds = 0.0
            return None
        self.zero_seconds += seconds
        if self.zero_seconds >= self.dead_seconds:
            self.zero_seconds = 0.0
            return "dead"
        return None

    def turn(self, text):
        """After each woken turn's speech-to-text. "deaf" after DEAF_TURNS empty ones in a row."""
        if not is_junk(text):
            self.empty_turns = 0
            self.dead_seconds = self.base_dead   # he talked: the mic works, back to the quick check
            return None
        self.empty_turns += 1
        if self.empty_turns >= self.deaf_turns:
            self.empty_turns = 0
            return "deaf"
        return None

    def should_say(self, kind):
        now = self.clock()
        if now - self.said.get(kind, -1e18) < self.say_every:
            return False
        self.said[kind] = now
        return True


shared = MicHealth()  # one per process (PC main loop + wake word, or the room hub)
