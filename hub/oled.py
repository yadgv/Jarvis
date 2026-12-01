"""The little 128x64 OLED on the room hub (SSD1306 or SH1106 over I2C).

Wiring on the Jetson Nano's 40-pin header (I2C bus 1):
  VCC -> pin 1 (3.3V)   GND -> pin 6   SDA -> pin 3   SCL -> pin 5
Check it's seen:  sudo i2cdetect -y -r 1   (shows 3c, sometimes 3d)
A 1.3" screen is usually an SH1106: put HUB_OLED_SH1106=1 in ~/.jarvis-hub/keys.env if the picture
is shifted or has a stripe down the side. HUB_OLED=0 turns the screen off.

Shows the clock and the song when idle, and listening / thinking / speaking with the words while
he's talking to Hikari. Runs on Python 3.8 (the Nano)."""
import os
import threading
import time
from datetime import datetime

W, H = 128, 64
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
INIT = (0xAE, 0xD5, 0x80, 0xA8, 0x3F, 0xD3, 0x00, 0x40, 0x8D, 0x14, 0x20, 0x02, 0xA1, 0xC8,
        0xDA, 0x12, 0x81, 0xCF, 0xD9, 0xF1, 0xDB, 0x40, 0xA4, 0xA6, 0xAF)
LABELS = {"listening": "Listening...", "thinking": "Thinking...", "speaking": "Hikari"}


def pages(img):
    """A 128x64 picture as the 8 rows of 128 bytes the screen wants (bit 0 = top pixel)."""
    import numpy as np
    bits = (np.asarray(img.convert("1"), dtype=np.uint8) > 0).astype(np.uint8)  # (64, 128)
    weights = (1 << np.arange(8, dtype=np.uint16)).reshape(1, 8, 1)
    return (bits.reshape(8, 8, W) * weights).sum(axis=1).astype(np.uint8)  # (8, 128)


def wrap(text, draw, font, width=W - 2, lines=3):
    out, line = [], ""
    for word in (text or "").split():
        trial = (line + " " + word).strip()
        if draw.textlength(trial, font=font) <= width if hasattr(draw, "textlength") else len(trial) <= 21:
            line = trial
        else:
            out.append(line)
            line = word
        if len(out) == lines:
            break
    if line and len(out) < lines:
        out.append(line)
    return out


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
        self.fonts = self._fonts()

    def _fonts(self):
        from PIL import ImageFont

        def load(name, size):
            try:
                return ImageFont.truetype(os.path.join(FONT_DIR, name), size)
            except (OSError, AttributeError):
                return ImageFont.load_default()
        return {"big": load("DejaVuSans-Bold.ttf", 28), "mid": load("DejaVuSans-Bold.ttf", 14),
                "small": load("DejaVuSans.ttf", 11)}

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

    def draw(self, now=None):
        from PIL import Image, ImageDraw
        now = now or datetime.now()
        img = Image.new("1", (W, H))
        d = ImageDraw.Draw(img)
        f = self.fonts
        if self.state != "idle" and time.time() - self.changed_at > 60:
            self.state = "idle"  # never stuck on "thinking"
        if self.state == "idle":
            shift = now.minute % 3  # move a pixel or two so nothing burns in
            clock = now.strftime("%I:%M").lstrip("0")
            w = d.textlength(clock, font=f["big"]) if hasattr(d, "textlength") else 70
            d.text(((W - w) / 2 + shift, 2 + shift), clock, font=f["big"], fill=1)
            d.text((2 + shift, 36), now.strftime("%a %d %b"), font=f["small"], fill=1)
            if self.song:
                d.text((2, 51), ("> " + self.song)[:24], font=f["small"], fill=1)
        else:
            d.text((2, 0), LABELS.get(self.state, self.state), font=f["mid"], fill=1)
            d.line((0, 17, W, 17), fill=1)
            for i, line in enumerate(wrap(self.text, d, f["small"])):
                d.text((1, 20 + i * 14), line, font=f["small"], fill=1)
        return img

    def loop(self, song=lambda: ""):
        """Redraw only when something on screen changes (about once a minute when idle), at low
        priority: the Nano's CPU is needed for hearing the wake word."""
        try:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 15)
        except (AttributeError, OSError):
            pass
        dim, shown = None, None
        while True:
            try:
                self.song = song() or ""
                now = datetime.now()
                night = not 7 <= now.hour < 23
                if night != dim:
                    self._cmd(0x81, 0x08 if night else 0xCF)  # dimmer at night
                    dim = night
                if self.state != "idle" and time.time() - self.changed_at > 60:
                    self.state = "idle"
                key = (self.state, self.text, self.song, now.strftime("%H:%M"))
                if key != shown:
                    self.show_image(self.draw(now))
                    shown = key
            except Exception as e:
                print("[oled] {}".format(e), flush=True)
                time.sleep(10)
            time.sleep(0.3)


_screen = None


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
