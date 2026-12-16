"""Now-playing card with touch controls, picture frames and web page cards."""
import os

from projector.apps import hooks
from projector.apps.base import DeskObject, CYAN, ORANGE, WHITE, mix, buttons_row, button_at


class NowPlaying(DeskObject):
    kind = "music"
    title = "Now playing"
    color = ORANGE
    default_size = (0.26, 0.16)
    BUTTONS = ("previous", "play_pause", "next")

    def on_tap(self, lx, ly):
        if ly < 0.55:
            return False
        action = self.BUTTONS[button_at(lx, 3)]
        hooks.call("media", action)
        return True

    def draw_content(self, c, x, y, w, h):
        np = hooks.call("now_playing") or {}
        title = np.get("title") or "Nothing playing"
        artist = np.get("artist") or ("say 'play some music'" if not np else "")
        c.text(x + 0.012, y + h * 0.18, title[:34], size=h * 0.18, color=WHITE, align="left", bold=True)
        c.text(x + 0.012, y + h * 0.4, artist[:40], size=h * 0.13, color=mix(self.color, f=0.2), align="left")
        buttons_row(c, x + 0.006, y + h * 0.58, w - 0.012, h * 0.34, ["|<<", "||" if np.get("playing") else ">", ">>|"],
                    color=self.color)


class ImageFrame(DeskObject):
    """A picture on the desk: a file path or a URL. Keeps its shape when resized."""
    kind = "photo"
    title = "Photo"
    color = CYAN
    default_size = (0.24, 0.26)

    def setup(self, src="", **_):
        self.src = src or ""
        self.title = os.path.basename(self.src)[:24] or "Photo"

    def draw_content(self, c, x, y, w, h):
        if self.src:
            c.image(x + 0.004, y + 0.004, w - 0.008, h - 0.008, self.src)
        else:
            c.text(x + w / 2, y + h / 2, "no picture", size=h * 0.1, color=mix(self.color, f=0.4))

    def state(self):
        return {"src": self.src}

    def load_state(self, s):
        self.setup(src=s.get("src", ""))

    def label(self):
        return "a photo (%s)" % (self.title or "picture")


class WebCard(DeskObject):
    """A link card. Tap the body to open it on the PC screen."""
    kind = "web"
    title = "Web"
    color = CYAN
    default_size = (0.24, 0.14)

    def setup(self, url="", text="", **_):
        self.url = url or ""
        self.text = text or self.url

    def on_tap(self, lx, ly):
        if self.url:
            hooks.call("open_url", self.url)
            return True
        return False

    def draw_content(self, c, x, y, w, h):
        host = self.url.split("//")[-1].split("/")[0] if self.url else ""
        c.text(x + 0.012, y + h * 0.3, (self.text or host)[:36], size=h * 0.2, color=WHITE, align="left", bold=True)
        c.text(x + 0.012, y + h * 0.62, host[:40], size=h * 0.15, color=self.color, align="left")
        c.text(x + w - 0.012, y + h * 0.85, "tap to open on PC", size=h * 0.11, color=mix(ORANGE, f=0.2), align="right")

    def state(self):
        return {"url": self.url, "text": self.text}

    def load_state(self, s):
        self.setup(url=s.get("url", ""), text=s.get("text", ""))

    def label(self):
        return "a link to %s" % (self.text or self.url)
