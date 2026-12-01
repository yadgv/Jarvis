"""Music on the room hub: YouTube audio through the speaker (Apple Music has no Linux player).

yt-dlp finds the song, mpv plays it (audio only) through PulseAudio, so it comes out of
the same speaker as Hikari. Voice commands (handle() returns a reply, or None if the words
weren't about music):
  play <song / artist>      pause / resume      volume up / down      what's playing
  stop / shut off music     stops the music and closes Chromium
Runs on Python 3.8 (the Nano)."""
import json
import os
import re
import shutil
import socket
import subprocess
import time

HUB_DIR = os.path.expanduser("~/.jarvis-hub")
SOCK = os.path.join(HUB_DIR, "mpv.sock")
VOLUME = 70     # normal music volume (mpv %)
DUCKED = 15     # while he's listening or talking

_proc = None
_title = ""
_volume = VOLUME
_ducked = False

_FILLER = r"(?:can you |could you |would you |will you |please |hikari,? |nour,? )*"
PLAY = re.compile(r"^" + _FILLER + r"(?:play|put on|queue up|start playing)\s+(?:me\s+)?(?:the\s+song\s+|some\s+)?(.+?)"
                  r"(?:\s+on\s+(?:youtube|spotify|apple music|the speaker))?(?:\s+please)?$")
GENERIC = re.compile(r"^(?:some\s+)?(?:music|a song|songs|something|anything|tunes)$")
STOP = re.compile(r"\b(?:stop|shut off|shut down|turn off|kill|end|close|cut)\b(?:\s+\w+){0,2}\s+"
                  r"(?:music|song|songs|youtube|chromium)\b|\b(?:music|song)\s+off\b")
PAUSE = re.compile(r"^" + _FILLER + r"(?:pause|hold)(?:\s+(?:it|the music|the song|that|music))?$")
RESUME = re.compile(r"^" + _FILLER + r"(?:resume|unpause|continue|keep playing|play again)"
                    r"(?:\s+(?:it|the music|the song|music|playing))?$")
LOUDER = re.compile(r"\b(?:louder|volume up|turn (?:it|the music|that) up|raise the volume)\b")
QUIETER = re.compile(r"\b(?:quieter|softer|volume down|turn (?:it|the music|that) down|lower (?:it|the volume|the music))\b")
WHAT = re.compile(r"\bwhat(?:'s| is)(?: this| that)?(?: song| playing)\b|\bwhat song\b|\bwho(?:'s| is) (?:this|singing)\b")
BARE_STOP = re.compile(r"^" + _FILLER + r"(?:stop|stop it|stop that|enough|off)$")


def _clean(text):
    return re.sub(r"[^\w' ]+", " ", (text or "").lower()).strip()


def _words(text):
    return re.sub(r"\s+", " ", _clean(text))


def playing():
    return _proc is not None and _proc.poll() is None


def now_playing():
    return _title if playing() else ""


def ytdlp():
    for p in (os.path.join(HUB_DIR, "bin", "yt-dlp"), os.path.join(HUB_DIR, "venv", "bin", "yt-dlp")):
        if os.path.exists(p):
            return p
    return shutil.which("yt-dlp")


def find(query):
    """Best audio stream for a YouTube search: (url, title) or (None, reason)."""
    tool = ytdlp()
    if not tool:
        return None, "I don't have yt-dlp yet, sir. Run the hub installer again."
    try:
        out = subprocess.run([tool, "--no-playlist", "-f", "bestaudio/best", "--get-title", "-g",
                              query if query.startswith("http") else "ytsearch1:" + query], capture_output=True, text=True, timeout=40)
    except (OSError, subprocess.TimeoutExpired):
        return None, "YouTube didn't answer, sir."
    lines = [x for x in out.stdout.splitlines() if x.strip()]
    if out.returncode != 0 or len(lines) < 2:
        print("[music] yt-dlp: " + (out.stderr or "").strip()[-300:], flush=True)
        return None, "I couldn't find that on YouTube, sir."
    return lines[-1], lines[0]


def _ipc(*command):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(1.0)
        s.connect(SOCK)
        s.sendall((json.dumps({"command": list(command)}) + "\n").encode())
        s.close()
        return True
    except (OSError, AttributeError):
        return False


def _kill_mpv():
    global _proc
    if _proc is not None and _proc.poll() is None:
        _proc.terminate()
        try:
            _proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            _proc.kill()
    _proc = None


def play(query):
    global _proc, _title
    if not shutil.which("mpv"):
        return "I don't have a music player yet, sir. Run the hub installer again."
    url, title = find(query)
    if not url:
        return title
    _kill_mpv()
    os.makedirs(HUB_DIR, exist_ok=True)
    _proc = subprocess.Popen(["mpv", "--no-video", "--really-quiet", "--ao=pulse",
                              "--volume={}".format(DUCKED if _ducked else _volume),
                              "--input-ipc-server=" + SOCK, url],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _title = title
    print("[music] playing: " + title, flush=True)
    return "Playing {}, sir.".format(title)


def stop():
    """Stop the music and close Chromium (he asked for both together)."""
    global _title
    was = playing()
    _kill_mpv()
    _title = ""
    for name in ("chromium", "chromium-browser"):
        subprocess.run(["pkill", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return "Music off, sir." if was else "Done, sir. Chromium's closed."


def stop_music():
    """Just the music (routines like movie time), leaving Chromium alone."""
    global _title
    _kill_mpv()
    _title = ""


def set_volume(v):
    global _volume
    _volume = max(5, min(100, v))
    if not _ducked:
        _ipc("set_property", "volume", _volume)
    return "Volume {}, sir.".format(_volume)


def duck(on):
    """Turn the music down while he's talking to Hikari, back up after."""
    global _ducked
    _ducked = bool(on)
    if playing():
        _ipc("set_property", "volume", DUCKED if on else _volume)


def handle(text):
    """A reply if this was about music, else None (so the rest of Hikari answers it)."""
    t = _words(text)
    if not t:
        return None
    if STOP.search(t) or (playing() and BARE_STOP.match(t)):
        return stop()
    m = PLAY.match(t)
    if m:
        query = m.group(1).strip()
        if query in ("it", "that", "again", "music again", "it again"):
            return handle("resume")
        if GENERIC.match(query):
            query = "top hits playlist"
        return play(query)
    if not playing():
        return None
    if PAUSE.match(t):
        _ipc("set_property", "pause", True)
        return "Paused, sir."
    if RESUME.match(t):
        _ipc("set_property", "pause", False)
        return "Resuming, sir."
    if LOUDER.search(t):
        return set_volume(_volume + 15)
    if QUIETER.search(t):
        return set_volume(_volume - 15)
    if WHAT.search(t) and _title:
        return "This is {}, sir.".format(_title)
    return None


if __name__ == "__main__":  # quick test on the Nano:  python hub/room_music.py play lofi
    import sys
    print(handle(" ".join(sys.argv[1:]) or "play lofi"))
    while playing():
        time.sleep(1)
