"""Wall mode video (ziad, Dec 16): the wall plays one YouTube video full screen on a loop.

    v = WallVideo(); v.start()   # background: download once (yt-dlp), then mpv full screen, looping
    v.playing() / v.failed / v.stop()
The video is downloaded once into <memory>/wall_video/ (<= WALL_VIDEO_MAX_HEIGHT, H.264 first so the
Nano can decode it), so the loop needs no internet after the first time. On the Jetson the GPU's hardware
decoder plays it (GStreamer, restarted at each end = the loop; low CPU and power), else mpv on top of the
projector window (on the hub: DISPLAY :0, set by hub_projector.find_display). With WALL_VIDEO_SOUND the
audio track is fetched too and played with --audio-file (no ffmpeg needed).
If there's no URL, no yt-dlp, no player, or the player dies straight away, `failed` says why and the
wall's own scenes (drawn underneath the whole time) are what shows: that's the fallback.
Python 3.8, stdlib only.
"""
import glob
import os
import re
import shutil
import subprocess
import threading
import time

DEFAULT_URL = "https://www.youtube.com/watch?v=h8UpC5JbMU0"
HUB_DIR = os.path.expanduser("~/.jarvis-hub")


def _cfg(name, default):
    env = os.environ.get(name)
    if env is not None:
        return env
    try:
        import config
        return getattr(config, name, default)
    except Exception:
        return default


def _on(v):
    return str(v).strip().lower() not in ("", "0", "false", "no", "off", "none")


def settings():
    """(url, sound, max_height) from config/.env. url "" = video off (scenes only)."""
    url = str(_cfg("WALL_VIDEO_URL", DEFAULT_URL) or "").strip()
    try:
        height = int(_cfg("WALL_VIDEO_MAX_HEIGHT", 720))
    except (TypeError, ValueError):
        height = 720
    return url, _on(_cfg("WALL_VIDEO_SOUND", False)), height


def video_id(url):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{6,})", url or "")
    return m.group(1) if m else re.sub(r"[^A-Za-z0-9_-]", "_", url or "")[-40:] or "video"


def ytdlp():
    for p in (os.path.join(HUB_DIR, "bin", "yt-dlp"), os.path.join(HUB_DIR, "venv", "bin", "yt-dlp")):
        if os.path.exists(p):
            return p
    return shutil.which("yt-dlp")


def cache_dir():
    try:
        import config
        base = getattr(config, "MEMORY_DIR", None)
    except Exception:
        base = None
    return os.path.join(base or HUB_DIR, "wall_video")


def video_formats(height):
    return "bv*[vcodec^=avc1][height<={h}]/bv*[height<={h}]/b[height<={h}]/b".format(h=int(height))


def jetson():
    return os.path.exists("/etc/nv_tegra_release")


def players(video, audio=None, which=shutil.which, on_jetson=None):
    """Commands that play `video` full screen, best first: [(name, cmd, loops_itself)].
    On the Jetson the GPU's hardware decoder (GStreamer nvv4l2decoder -> nvoverlaysink) comes first: mpv
    decodes on the CPU, and the hub already browns out under load (soctherm OC ALARM, Dec 16)."""
    out = []
    on_jetson = jetson() if on_jetson is None else on_jetson
    if on_jetson and not audio and which("gst-launch-1.0"):
        out.append(("gstreamer", ["gst-launch-1.0", "-q", "filesrc", "location=" + video, "!", "qtdemux", "!",
                                  "h264parse", "!", "nvv4l2decoder", "!", "nvoverlaysink", "sync=true"], False))
    if which("mpv"):
        cmd = ["mpv", "--fs", "--loop-file=inf", "--ontop", "--no-osc", "--osd-level=0", "--no-border",
               "--really-quiet", "--no-input-default-bindings", "--cursor-autohide=always", "--hwdec=auto",
               "--title=hikari-wall-video"]
        cmd += ["--audio-file=" + audio] if audio else ["--mute=yes"]
        out.append(("mpv", cmd + [video], True))
    if which("ffplay") and not audio:  # ffplay can't add a second audio file
        out.append(("ffplay", ["ffplay", "-fs", "-loop", "0", "-loglevel", "quiet", "-an", video], True))
    return out


class WallVideo:
    def __init__(self, url=None, sound=None, height=None, log=print, popen=subprocess.Popen, run=subprocess.run,
                 which=shutil.which, tool=None):
        u, s, h = settings()
        self.url = u if url is None else url
        self.sound = s if sound is None else sound
        self.height = h if height is None else height
        self.log, self.popen, self.run, self.which, self.tool = log, popen, run, which, tool
        self.proc, self.failed, self.state, self.player, self.poll = None, "", "idle", "", 0.5
        self.stopped = False
        self.lock = threading.Lock()
        self.thread = None

    def enabled(self):
        return bool(self.url)

    def start(self):
        """Begin in the background (the download can take a minute the first time)."""
        if not self.url:
            self.failed = "no WALL_VIDEO_URL"
            return False
        self.stopped, self.failed, self.state = False, "", "starting"
        self.thread = threading.Thread(target=self._run, name="wall-video", daemon=True)
        self.thread.start()
        return True

    def playing(self):
        p = self.proc
        return p is not None and p.poll() is None

    def stop(self):
        with self.lock:
            self.stopped = True
            p, self.proc = self.proc, None
        if p is not None and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=3)
            except Exception:
                p.kill()
        self.state = "stopped"

    # ---- background ----
    def _fail(self, why):
        self.failed, self.state = why, "failed"
        self.log("[wall] video off, showing the scenes instead: " + why)

    def _fetch(self, fmt, name):
        """Download once; the cached file's path, or None."""
        folder = cache_dir()
        os.makedirs(folder, exist_ok=True)
        base = os.path.join(folder, "{}.{}".format(video_id(self.url), name))
        done = [p for p in glob.glob(base + ".*") if not p.endswith((".part", ".ytdl", ".temp"))]
        if done:
            return done[0]
        tool = self.tool or ytdlp()
        if not tool:
            return None
        self.state = "downloading"
        try:
            out = self.run([tool, "--no-playlist", "-q", "--no-warnings", "-f", fmt, "-o", base + ".%(ext)s",
                            self.url], capture_output=True, text=True, timeout=900)
        except Exception as e:
            self.log("[wall] yt-dlp: {}".format(e))
            return None
        if getattr(out, "returncode", 1) != 0:
            self.log("[wall] yt-dlp: " + (getattr(out, "stderr", "") or "").strip()[-300:])
            return None
        done = [p for p in glob.glob(base + ".*") if not p.endswith((".part", ".ytdl", ".temp"))]
        return done[0] if done else None

    def _run(self):
        if not players("x", which=self.which, on_jetson=False):
            return self._fail("no video player (install mpv)")
        video = self._fetch(video_formats(self.height), "video")
        if not video:
            return self._fail("couldn't download {} (is yt-dlp installed?)".format(self.url))
        audio = self._fetch("ba[ext=m4a]/ba", "audio") if self.sound else None
        options = players(video, audio, which=self.which)
        quick = 0
        while options and not self.stopped:
            name, cmd, _ = options[0]
            with self.lock:
                if self.stopped:
                    return
                try:
                    self.proc = self.popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL)
                except Exception as e:
                    self.log("[wall] {} didn't start ({})".format(name, e))
                    options.pop(0)
                    continue
            self.state, self.player = "playing", name
            self.log("[wall] playing {} on a loop ({})".format(os.path.basename(video), name))
            began = time.monotonic()
            while not self.stopped and self.proc is not None and self.proc.poll() is None:
                time.sleep(self.poll)
            if self.stopped:
                return
            # it ended: GStreamer at the end of every pass (restart = the loop); anything else crashed
            if time.monotonic() - began < 3.0:
                quick += 1
                if quick >= 2:  # this player doesn't work here: try the next one
                    self.log("[wall] {} quit straight away".format(name))
                    options.pop(0)
                    quick = 0
            else:
                quick = 0
            time.sleep(0.2)
        if not self.stopped:
            self.proc = None
            self._fail("no player could play it")
