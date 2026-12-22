"""Music on the room hub: YouTube audio through the speaker (Apple Music has no Linux player).

yt-dlp finds the song, mpv plays it (audio only) through PulseAudio, so it comes out of
the same speaker as Hikari. Voice commands (handle() returns a reply, or None if the words
weren't about music):
  play <song / artist>      pause / resume      volume up / down      what's playing
  play my <name> playlist   a whole YouTube playlist, song after song ("shuffle ..." mixes it)
  skip / next song          previous song / go back
  stop / shut off music     stops the music and closes Chromium
His own playlists can be named in ~/.jarvis-hub/playlists.json: {"gym": "https://youtube.com/playlist?list=..."};
any other name is searched for as a YouTube playlist.
Runs on Python 3.8 (the Nano)."""
import difflib
import json
import os
import random
import re
import shutil
import socket
import subprocess
import threading
import time

HUB_DIR = os.path.expanduser("~/.jarvis-hub")
SOCK = os.path.join(HUB_DIR, "mpv.sock")
VOLUME = 70     # normal music volume (mpv %)
DUCKED = 15     # while he's listening or talking

_proc = None
_title = ""
_volume = VOLUME
_ducked = False
_queue = []       # playlist: YouTube video ids, played in order
_qi = 0           # which one is on
_qname = ""
_gen = 0          # bumped whenever we start or stop mpv ourselves, so the watcher knows a song ended on its own
_lock = threading.RLock()
SAVED = os.path.join(HUB_DIR, "playlists.json")
MAX_TRACKS = 200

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
VOLUME_TO = re.compile(r"^" + _FILLER + r"(?:(?:set|turn|put|change) )?(?:the )?(?:music )?volume (?:up |down )?(?:to |at )?(\d{1,3})(?: percent)?$|"
                       r"^" + _FILLER + r"(?:set|turn|put) (?:the )?music (?:up |down )?(?:to |at )(\d{1,3})(?: percent)?$")
WHAT = re.compile(r"\bwhat(?:'s| is)(?: this| that)?(?: song| playing)\b|\bwhat song\b|\bwho(?:'s| is) (?:this|singing)\b")
SHUFFLE = re.compile(r"^" + _FILLER + r"shuffle\s+(?:me\s+)?(.+?)(?:\s+please)?$")
LISTWORD = re.compile(r"\bplay ?list\b|[?&]list=")
NEXT = re.compile(r"^" + _FILLER + r"(?:skip|next|skip (?:it|this|that|this one|this song|the song|song)|"
                  r"next (?:one|song|track)|play the next (?:one|song)|skip to the next (?:one|song))$")
PREV = re.compile(r"^" + _FILLER + r"(?:previous|go back|back|(?:play )?(?:the )?(?:previous|last) (?:one|song|track)|"
                  r"play that (?:again|one again)|replay(?: that| it| the last one)?)$")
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


def _start(url, title):
    global _proc, _title, _gen
    _kill_mpv()
    _gen += 1
    os.makedirs(HUB_DIR, exist_ok=True)
    _proc = subprocess.Popen(["mpv", "--no-video", "--really-quiet", "--ao=pulse",
                              "--volume={}".format(DUCKED if _ducked else _volume),
                              "--input-ipc-server=" + SOCK, url],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _title = title
    print("[music] playing: " + title, flush=True)


def play(query):
    """One song (ends any playlist)."""
    global _queue, _qname
    if not shutil.which("mpv"):
        return "I don't have a music player yet, sir. Run the hub installer again."
    url, title = find(query)
    if not url:
        return title
    with _lock:
        _queue, _qname = [], ""
        _start(url, title)
    return "Playing {}, sir.".format(title)


# ---------- whole playlists ----------
# His own YouTube playlists, built in (playlists.json can add more or override these).
DEFAULT_PLAYLISTS = {
    "nightcore": "https://www.youtube.com/playlist?list=PL2AZyrVShtHad6u8iW59F5CVLt2KggJdd",
    "nasheed": "https://www.youtube.com/playlist?list=PL2AZyrVShtHbMlsDixEDaumejWgYePhmM",
}


def saved_playlists():
    found = dict(DEFAULT_PLAYLISTS)
    try:
        with open(SAVED) as f:
            data = json.load(f)
        found.update({k.lower().strip(): v for k, v in data.items() if isinstance(v, str)})
    except (OSError, ValueError, AttributeError):
        pass
    return found


def _flat(url, limit):
    """JSON entries of a YouTube list page (search results or a playlist), without opening each video."""
    tool = ytdlp()
    if not tool:
        return None
    try:
        out = subprocess.run([tool, "--flat-playlist", "-j", "--playlist-end", str(limit), url],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows = []
    for line in out.stdout.splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    return rows


def find_playlist(name):
    """(playlist url, how he'll hear its name) for a saved name, a link, or a YouTube playlist search."""
    key = re.sub(r"^(?:my|the|our)\s+|\s+play ?list$", "", name.strip()).strip()
    saved = saved_playlists()
    close = difflib.get_close_matches(key, list(saved), n=1, cutoff=0.8)   # "nasheeds" = nasheed
    if close:
        return saved[close[0]], close[0]
    if "list=" in name:
        return name, "that playlist"
    rows = _flat("https://www.youtube.com/results?sp=EgIQAw%3D%3D&search_query="
                 + re.sub(r"\s+", "+", key + " playlist"), 3)
    for r in rows or []:
        pid = r.get("id") or ""
        url = r.get("url") or ""
        if "list=" in url:
            return url, r.get("title") or key
        if pid.startswith(("PL", "OL", "RD", "UU")):
            return "https://www.youtube.com/playlist?list=" + pid, r.get("title") or key
    return None, key


def play_playlist(name, shuffle=False):
    """A whole playlist, song after song; skip / previous move through it."""
    global _queue, _qi, _qname
    if not shutil.which("mpv"):
        return "I don't have a music player yet, sir. Run the hub installer again."
    if not ytdlp():
        return "I don't have yt-dlp yet, sir. Run the hub installer again."
    url, label = find_playlist(name)
    if not url:
        return "I couldn't find a {} playlist on YouTube, sir.".format(label)
    ids = [r.get("id") for r in _flat(url, MAX_TRACKS) or [] if len(r.get("id") or "") == 11]
    if not ids:
        return "That playlist looks empty, sir."
    if shuffle:
        random.shuffle(ids)
    with _lock:
        _queue, _qi, _qname = ids, 0, label
        ok = _play_at(0)
    if not ok:
        return "I couldn't play anything from {}, sir.".format(label)
    return "{} the {} playlist, sir. {} songs, starting with {}.".format(
        "Shuffling" if shuffle else "Playing", label, len(ids), _title)


def _play_at(i, step=1):
    """Start queue item i; a song YouTube won't play is skipped (up to 5 in a row). True if one started."""
    global _qi
    for _ in range(5):
        if not 0 <= i < len(_queue):
            return False
        url, title = find("https://www.youtube.com/watch?v=" + _queue[i])
        if url:
            _qi = i
            _start(url, title)
            threading.Thread(target=_watch, args=(_gen,), daemon=True).start()
            return True
        i += step
    return False


def _watch(gen):
    """When a playlist song finishes by itself, start the next one."""
    while True:
        time.sleep(1)
        with _lock:
            if gen != _gen or not _queue:
                return
            if _proc is not None and _proc.poll() is None:
                continue
            if not _play_at(_qi + 1):
                _end_queue()
            return


def _end_queue():
    global _queue, _qname
    _queue, _qname = [], ""


def skip(step=1):
    with _lock:
        if not _queue:
            return "There's no playlist on, sir."
        if _play_at(max(0, _qi + step), step if step > 0 else 1):
            return "Here's {}, sir.".format(_title)
        if step > 0:
            stop_music()
            return "That was the end of the playlist, sir."
        return "I couldn't go back, sir."


def stop():
    """Stop the music and close Chromium (he asked for both together)."""
    global _title, _gen
    was = playing()
    with _lock:
        _gen += 1
        _end_queue()
        _kill_mpv()
    _title = ""
    for name in ("chromium", "chromium-browser"):
        subprocess.run(["pkill", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return "Music off, sir." if was else "Done, sir. Chromium's closed."


def stop_music():
    """Just the music (routines like movie time), leaving Chromium alone."""
    global _title, _gen
    with _lock:
        _gen += 1
        _end_queue()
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


def idle(text):
    """"Next song" / "pause the music" / "what's playing" with nothing on (and the PC off): say so, else None.
    Dec 22: the chat brain answered these with "the PC's off"."""
    t = _words(text)
    about = WHAT.search(t) or ((NEXT.match(t) or PREV.match(t) or PAUSE.match(t) or RESUME.match(t)) and
                               re.search(r"\b(?:songs?|track|music|playing|skip)\b", t))
    return "Nothing's playing, sir." if about and not playing() else None


def handle(text):
    """A reply if this was about music, else None (so the rest of Hikari answers it)."""
    t = _words(text)
    if not t:
        return None
    if STOP.search(t) or (playing() and BARE_STOP.match(t)):
        return stop()
    m = SHUFFLE.match(t)
    if m and m.group(1).strip() not in ("it", "this", "that", "them", "on", "off"):
        return play_playlist(m.group(1).strip(), shuffle=True)
    m = PLAY.match(t)
    if m:
        query = m.group(1).strip()
        if query in ("it", "that", "again", "music again", "it again"):
            return handle("resume")
        if GENERIC.match(query):
            return play_playlist("top hits")
        by = re.match(r"(?:something|songs?|music|anything) (?:by|from) (.+)$", query)
        if by:  # "play something by Drake" played a song called "Something" (Dec 22)
            return play_playlist(by.group(1) + " songs")
        if LISTWORD.search(query) or LISTWORD.search(text or ""):
            return play_playlist(re.search(r"https?://\S+", text).group(0) if "list=" in (text or "") else query)
        return play(query)
    m = VOLUME_TO.match(t)
    if m:  # also before the music starts
        return set_volume(int(m.group(1) or m.group(2)))
    if _queue and NEXT.match(t):
        return skip(1)
    if _queue and PREV.match(t):
        return skip(-1)
    if not playing():
        return None
    if re.match(r"^" + _FILLER + r"(?:skip|next)\b", t) and NEXT.match(t):
        return "There's no playlist on, sir, just this song."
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
        return "This is {}, sir.".format(_title) + (" From the {} playlist.".format(_qname) if _queue else "")
    return None


if __name__ == "__main__":  # quick test on the Nano:  python hub/room_music.py play lofi
    import sys
    print(handle(" ".join(sys.argv[1:]) or "play lofi"))
    while playing():
        time.sleep(1)
