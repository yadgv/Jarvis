"""The little 128x64 OLED on the room hub (SSD1306 or SH1106 over I2C).

Wiring on the Jetson Nano's 40-pin header (I2C bus 1):
  VCC -> pin 1 (3.3V)   GND -> pin 6   SDA -> pin 3   SCL -> pin 5
Check it's seen:  sudo i2cdetect -y -r 1   (shows 3c, sometimes 3d)
A 1.3" screen is usually an SH1106: put HUB_OLED_SH1106=1 in ~/.jarvis-hub/keys.env if the picture
is shifted or has a stripe down the side. HUB_OLED=0 turns the screen off.

A face drawn with Pillow shapes: idle blinks now and then and takes turns with a big clock and the
date; listening opens the eyes wide; thinking looks side to side with a spinner; speaking adds a
pulsing bar under the eyes. Hikari's words show under the face, and a playing song scrolls along
the bottom. When something is wrong (mic off, an error: hub/alerts.py) an alert screen joins the
idle turns, and pops up at once for a few seconds when a new alert appears. frame() draws one picture with no screen attached (tests use it). Runs on Python 3.8."""
import math
import os
import threading
import time
from datetime import datetime

W, H = 128, 64
FPS = 5
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
INIT = (0xAE, 0xD5, 0x80, 0xA8, 0x3F, 0xD3, 0x00, 0x40, 0x8D, 0x14, 0x20, 0x02, 0xA1, 0xC8,
        0xDA, 0x12, 0x81, 0xCF, 0xD9, 0xF1, 0xDB, 0x40, 0xA4, 0xA6, 0xAF)
IDLE_EYES, IDLE_CLOCK = 12, 8  # seconds of face, then seconds of clock, over and over
IDLE_ALERT = 6  # then seconds of the alert screen, only while there are alerts
POP_UP = 8  # a new alert shows straight away for this long
BLINK_EVERY = 4.0


def pages(img):
    """A 128x64 picture as the 8 rows of 128 bytes the screen wants (bit 0 = top pixel)."""
    import numpy as np
    bits = (np.asarray(img.convert("1"), dtype=np.uint8) > 0).astype(np.uint8)  # (64, 128)
    weights = (1 << np.arange(8, dtype=np.uint16)).reshape(1, 8, 1)
    return (bits.reshape(8, 8, W) * weights).sum(axis=1).astype(np.uint8)  # (8, 128)


def _tw(draw, text, font):
    if hasattr(draw, "textlength"):
        return draw.textlength(text, font=font)
    return len(text) * 6


def wrap(text, draw, font, width=W - 2, lines=3):
    out, line = [], ""
    for word in (text or "").split():
        trial = (line + " " + word).strip()
        if _tw(draw, trial, font) <= width if hasattr(draw, "textlength") else len(trial) <= 21:
            line = trial
        else:
            out.append(line)
            line = word
        if len(out) == lines:
            break
    if line and len(out) < lines:
        out.append(line)
    return out


def load_fonts():
    from PIL import ImageFont

    def load(name, size):
        try:
            return ImageFont.truetype(os.path.join(FONT_DIR, name), size)
        except (OSError, AttributeError):
            try:
                return ImageFont.load_default(size)
            except TypeError:  # old Pillow
                return ImageFont.load_default()
    return {"big": load("DejaVuSans-Bold.ttf", 28), "mid": load("DejaVuSans-Bold.ttf", 14),
            "small": load("DejaVuSans.ttf", 11)}


def _eyes(d, cy, w, h, look=0, shift=0):
    """Two rounded white eyes centred on row cy; h is how open they are (2 = shut)."""
    h = max(2, int(h))
    for cx in (40, 88):
        x0 = cx - w // 2 + look + shift
        y0 = cy - h // 2
        box = (x0, y0, x0 + w, y0 + h)
        r = min(6, h // 2)
        if r > 1 and hasattr(d, "rounded_rectangle"):
            d.rounded_rectangle(box, radius=r, fill=1)
        else:
            d.rectangle(box, fill=1)


def _scroll(d, song, font, t, y):
    """The song title along the bottom, sliding left when it's too long to fit."""
    label = "> " + song
    tw = int(_tw(d, label, font))
    if tw <= W - 4:
        d.text((2, y), label, font=font, fill=1)
        return
    gap = 24
    off = int(t * 20) % (tw + gap)
    d.text((2 - off, y), label, font=font, fill=1)
    d.text((2 - off + tw + gap, y), label, font=font, fill=1)


def _alert(d, alerts, font, shift):
    """A warning triangle on the left and up to three alert lines on the right."""
    x, y = 2 + shift, 10 + shift
    d.polygon([(x + 16, y), (x, y + 30), (x + 32, y + 30)], outline=1)
    d.rectangle((x + 15, y + 9, x + 17, y + 20), fill=1)
    d.rectangle((x + 15, y + 23, x + 17, y + 25), fill=1)
    rows = []
    for a in alerts:
        rows += wrap(a, d, font, width=W - 42, lines=2)
    for i, line in enumerate(rows[:4]):
        d.text((40, 4 + i * 14), line, font=font, fill=1)


def frame(state="idle", text="", song="", now=None, t=None, fonts=None, alerts=(), pop=False):
    """Draw one picture of the screen. t is seconds (any clock) and drives the animation.
    alerts: short texts for the alert screen (idle only); pop shows it now, whatever the turn."""
    from PIL import Image, ImageDraw
    now = now or datetime.now()
    t = time.time() if t is None else t
    f = fonts or load_fonts()
    img = Image.new("1", (W, H))
    d = ImageDraw.Draw(img)
    shift = now.minute % 3  # move a pixel or two so nothing burns in
    if state == "idle":
        cycle = IDLE_EYES + IDLE_CLOCK + (IDLE_ALERT if alerts else 0)
        if alerts and (pop or t % cycle >= IDLE_EYES + IDLE_CLOCK):
            _alert(d, alerts, f["small"], shift)
            return img
        if t % cycle >= IDLE_EYES:
            clock = now.strftime("%I:%M").lstrip("0")  # 12-hour, like before
            d.text(((W - _tw(d, clock, f["big"])) / 2 + shift, 1 + shift), clock, font=f["big"], fill=1)
            date = now.strftime("%a %d %b")
            d.text(((W - _tw(d, date, f["small"])) / 2, 35), date, font=f["small"], fill=1)
        else:
            blink = t % BLINK_EVERY < 1.0 / FPS
            _eyes(d, (22 if song else 28) + shift, 22, 2 if blink else 20, shift=shift)
        if song:
            _scroll(d, song, f["small"], t, H - 13)
        return img
    lines = wrap(text, d, f["small"], lines=2)
    cy = 14 if lines else 28
    if state == "listening":
        _eyes(d, cy, 28, 26 if lines else 34)
    elif state == "thinking":
        look = int(round(10 * math.sin(t * 2.5)))
        _eyes(d, cy, 22, 16 if lines else 22, look=look)
        step = int(t * FPS) % 3  # three dots, one lit at a time
        for i in range(3):
            x = W - 14 + i * 4
            if i == step:
                d.rectangle((x, 2, x + 2, 4), fill=1)
            else:
                d.point((x + 1, 3), fill=1)
    else:  # speaking (and anything new)
        _eyes(d, cy - 2, 22, 14 if lines else 18)
        level = abs(math.sin(t * 9) * math.sin(t * 2.3))
        half = 4 + int(36 * level)
        by = cy + 10 if lines else cy + 16
        d.rectangle((W // 2 - half, by, W // 2 + half, by + 2), fill=1)
    top = 34 if len(lines) > 1 else 40
    for i, line in enumerate(lines):
        d.text((1, top + i * 14), line, font=f["small"], fill=1)
    return img


class Screen:
    def __init__(self, bus=1):
        from smbus2 import SMBus
        self.bus = SMBus(bus)
        self.addr = None
        for a in (0x3C, 0x3D):
            try:
                self.bus.read_byte(a)
                self.addr = a
                break
            except OSError:
                pass
        if self.addr is None:
            raise OSError("no screen at 0x3c/0x3d on I2C bus {}".format(bus))
        self.offset = 2 if os.getenv("HUB_OLED_SH1106", "") == "1" else 0
        self.state, self.text, self.song = "idle", "", ""
        self.changed_at = time.time()
        self.lock = threading.Lock()
        self._cmd(*INIT)
        self.fonts = load_fonts()

    def _cmd(self, *c):
        for i in range(0, len(c), 16):
            self.bus.write_i2c_block_data(self.addr, 0x00, list(c[i:i + 16]))

    def show_image(self, img):
        rows = pages(img)
        with self.lock:
            for p in range(8):
                col = self.offset
                self._cmd(0xB0 + p, col & 0x0F, 0x10 | (col >> 4))
                data = rows[p].tolist()
                for i in range(0, W, 32):
                    self.bus.write_i2c_block_data(self.addr, 0x40, data[i:i + 32])

    def set(self, state, text=""):
        self.state, self.text, self.changed_at = state, text or "", time.time()

    def draw(self, now=None, t=None):
        if self.state != "idle" and time.time() - self.changed_at > 60:
            self.state = "idle"  # never stuck on "thinking"
        try:
            import alerts
            texts, pop = alerts.texts(), time.time() - alerts.newest_at() < POP_UP
        except Exception:  # never let the alert screen break the face
            texts, pop = [], False
        return frame(self.state, self.text, self.song, now, t, self.fonts, texts, pop)

    def loop(self, song=lambda: ""):
        """About 5 pictures a second, sent to the screen only when one differs from the last, at
        low priority: the Nano's CPU is needed for hearing the wake word."""
        try:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 15)
        except (AttributeError, OSError):
            pass
        dim, shown, asked, power = None, None, 0.0, True
        while True:
            try:
                # the desk sensor (presence.py): "dim" / "off" while he's away; anything happening wakes it
                level = _level if self.state == "idle" else "on"
                if (level != "off") != power:
                    power = level != "off"
                    self._cmd(0xAF if power else 0xAE)
                if not power:
                    time.sleep(0.5)
                    continue
                if time.time() - asked > 2:  # asking the player is the slow part
                    self.song = song() or ""
                    asked = time.time()
                now = datetime.now()
                night = not 7 <= now.hour < 23
                want = 0x01 if level == "dim" else 0x08 if night else 0xCF  # dimmer at night / when away
                if want != dim:
                    self._cmd(0x81, want)
                    dim = want
                img = self.draw(now)
                raw = img.tobytes()
                if raw != shown:
                    self.show_image(img)
                    shown = raw
            except Exception as e:
                print("[oled] {}".format(e), flush=True)
                time.sleep(10)
            time.sleep(1.0 / FPS)


_screen = None
_level = "on"  # from the desk sensor: on / dim / off


def presence(level):
    """The desk sensor says he's here ("on") or away a while ("dim", then "off")."""
    global _level
    _level = level if level in ("on", "dim", "off") else "on"


def start(song=lambda: "", log=print):
    """Find the screen and keep it updated. Quietly does nothing if there isn't one."""
    global _screen
    if os.getenv("HUB_OLED", "1") == "0":
        return None
    try:
        _screen = Screen(int(os.getenv("HUB_OLED_BUS", "1")))
    except Exception as e:
        log("no OLED screen ({})".format(e))
        return None
    threading.Thread(target=_screen.loop, args=(song,), daemon=True).start()
    log("OLED screen on at 0x{:x}".format(_screen.addr))
    return _screen


def show(state, text=""):
    if _screen is not None:
        _screen.set(state, text)
