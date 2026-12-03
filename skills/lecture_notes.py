"""Lecture and meeting notes: Hikari listens to a class or a call, then writes a
summary and the to-dos into Documents/School.

    "Take notes on this lecture"               (listens with the mic)
    "Take notes on this Thermo lecture"        -> School/Thermo/Notes/...
    "Take notes on this call"                  (records the computer's sound too: Zoom, Teams)
    "Stop taking notes" / "that's the end of the class"
    "Are you still taking notes?"

While it listens, every minute of sound is turned into text with the local
Whisper (free, on the PC) and added to "<date> <title> - transcript.txt", so a
crash or a closed laptop loses at most a minute. When he says stop, the free
models (Groq first; Claude only last, and only after he says yes) write
"<date> <title> - notes.md": summary, key points, to-dos and dates.
If no model can be reached, the transcript is kept and "summarize my last
notes" makes the notes later.
"""
import os
import queue
import re
import threading
import time
from datetime import datetime

import numpy as np

import config

RATE = 16000
CHUNK_SECONDS = 60          # transcribe each minute as it comes
QUIET_LEVEL = 0.004         # a minute quieter than this (mean |amplitude|) is skipped: no speech in it
OPEN_WHEN_DONE = True       # open the notes file when it's written
PIECE_CHARS = 12000         # a long class is summarized a piece at a time, then merged

NOTES_SYSTEM = (
    "You turn a transcript of a class lecture or a meeting/call into clear study notes for a university "
    "engineering student. The transcript is from speech recognition, so fix obvious mis-heard words. "
    "Write Markdown with exactly these sections:\n"
    "## Summary\n(4-8 sentences)\n"
    "## Key points\n(bullets: concepts, formulas, definitions, decisions)\n"
    "## To-dos\n(bullets as '- [ ] task (due date if said)': homework, readings, things he must do or send; "
    "write '- None mentioned' if there are none)\n"
    "## Dates and deadlines\n(bullets, or '- None mentioned')\n"
    "Only use what is in the transcript. No preamble.")
PIECE_SYSTEM = ("Summarize this part of a lecture or meeting transcript as dense bullet notes. Keep every "
                "formula, definition, decision, task, due date and deadline that is said. No preamble.")

_lock = threading.Lock()
_session = None             # the notes being taken now, or None
_last = {}                  # {"transcript": path, "notes": path} of the last finished session


class _Session:
    def __init__(self, title, course, source, folder):
        self.title, self.course, self.source, self.folder = title, course, source, folder
        self.started = datetime.now()
        stem = f"{self.started:%Y-%m-%d %H%M} {title}"
        self.transcript = os.path.join(folder, f"{stem} - transcript.txt")
        self.notes = os.path.join(folder, f"{stem} - notes.md")
        self.stop = threading.Event()
        self.audio = queue.Queue()
        self.minutes = 0
        self.error = ""
        self.threads = []


# ---------- where the notes go ----------

def _clean(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", str(name or "")).strip(" .")
    return re.sub(r"\s+", " ", name)[:60]


def school_folder():
    return getattr(config, "SCHOOL_FOLDER", "") or os.path.join(os.path.expanduser("~"), "Documents", "School")


def _folder_for(course):
    """School/<course>/Notes for a class (an existing class folder if one matches), else School/Notes."""
    root = school_folder()
    course = _clean(course)
    if course:
        try:
            for name in os.listdir(root):
                if os.path.isdir(os.path.join(root, name)) and course.lower() in name.lower():
                    course = name       # "thermo" -> the "MECE 2320 Thermodynamics" folder Canvas made
                    break
        except OSError:
            pass
        return os.path.join(root, course, "Notes")
    return os.path.join(root, "Notes")


# ---------- listening ----------

def _mic_reader(s):
    """The mic, read alongside Hikari's own listening (Windows lets two programs share it)."""
    import sounddevice as sd
    block = RATE // 2
    with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=block,
                        device=getattr(config, "NOTES_MIC_DEVICE", None) or config.MIC_DEVICE) as stream:
        while not s.stop.is_set():
            data, _ = stream.read(block)
            s.audio.put(("mic", data[:, 0].copy()))


def _speaker_reader(s):
    """What the computer is playing (the other people on a call), via the 'soundcard' package's loopback."""
    import soundcard as sc   # pip install soundcard
    speaker = sc.default_speaker()
    loop = sc.get_microphone(speaker.name, include_loopback=True)
    block = RATE // 2
    with loop.recorder(samplerate=RATE, channels=1) as rec:
        while not s.stop.is_set():
            data = rec.record(numframes=block)
            s.audio.put(("pc", np.asarray(data, dtype=np.float32).reshape(len(data), -1).mean(axis=1)))


def _mix(parts):
    """One track from the mic and the computer's sound (same rate), so both sides of a call are in it."""
    tracks = [np.concatenate(v) for v in parts.values() if v]
    if not tracks:
        return np.zeros(0, dtype=np.float32)
    n = max(len(t) for t in tracks)
    out = np.zeros(n, dtype=np.float32)
    for t in tracks:
        out[:len(t)] += t
    return np.clip(out, -1.0, 1.0)


def _transcribe(audio) -> str:
    if len(audio) < RATE or float(np.abs(audio).mean()) < QUIET_LEVEL:
        return ""
    from audio import stt
    return stt.transcribe(audio).strip()


def _append(s, text):
    if not text:
        return
    with open(s.transcript, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now():%H:%M}] {text}\n")


def _worker(s):
    """Collect a minute of sound, turn it into text, add it to the transcript; repeat until stopped."""
    parts, got, last = {}, 0, time.monotonic()
    while True:
        try:
            src, data = s.audio.get(timeout=0.5)
            parts.setdefault(src, []).append(data)
            got = max(got, sum(len(d) for d in parts[src]))
        except queue.Empty:
            pass
        done = s.stop.is_set() and s.audio.empty()
        if got >= CHUNK_SECONDS * RATE or (done and got):
            try:
                _append(s, _transcribe(_mix(parts)))
            except Exception as e:
                s.error = f"{type(e).__name__}: {e}"
                print(f"[notes] couldn't transcribe a minute: {s.error}")
            s.minutes += 1
            parts, got, last = {}, 0, time.monotonic()
        if done:
            return
        if not any(t.is_alive() for t in s.threads[:-1]) and s.audio.empty() and time.monotonic() - last > 5 and not got:
            return   # the reader died (mic unplugged): nothing more is coming


def _reader(fn, s):
    try:
        fn(s)
    except Exception as e:
        s.error = f"{type(e).__name__}: {e}"
        print(f"[notes] stopped listening: {s.error}")


# ---------- the notes ----------

def _pieces(text, size=PIECE_CHARS):
    out, cur = [], ""
    for line in text.splitlines(keepends=True):
        if len(cur) + len(line) > size and cur:
            out.append(cur)
            cur = ""
        cur += line
    if cur.strip():
        out.append(cur)
    return out


def summarize(transcript_text, title="", course=""):
    """The Markdown notes for a transcript (free models first; brain.llm asks before Claude)."""
    from brain import llm
    head = f"Title: {title}\n" + (f"Course: {course}\n" if course else "")
    pieces = _pieces(transcript_text)
    if len(pieces) > 1:
        bullets = [llm.complete(PIECE_SYSTEM, f"{head}Part {i + 1} of {len(pieces)}:\n\n{p}",
                                max_tokens=1200, small=False) for i, p in enumerate(pieces)]
        body = "Notes from each part, in order:\n\n" + "\n\n".join(bullets)
    else:
        body = "Transcript:\n\n" + transcript_text
    return llm.complete(NOTES_SYSTEM, head + "\n" + body, max_tokens=2000, small=False)


def _write_notes(transcript, notes_path, title, course, started=None):
    with open(transcript, encoding="utf-8") as f:
        text = f.read()
    if len(text.strip()) < 40:
        return None
    notes = summarize(text, title, course).strip()
    when = f"{started:%A %B %d, %Y %H:%M}" if started else ""
    with open(notes_path, "w", encoding="utf-8") as f:
        f.write(f"# {title}\n\n" + (f"*{course} · {when}*\n\n" if course else f"*{when}*\n\n" if when else "")
                + notes + f"\n\n---\nFull transcript: {os.path.basename(transcript)}\n")
    try:
        from skills import my_files
        threading.Thread(target=my_files.index_file, args=(notes_path,), daemon=True).start()  # askable right away
    except Exception as exc:
        print("[notes] couldn't index the notes ({}: {})".format(type(exc).__name__, exc))
    return notes


def _todos(notes):
    m = re.search(r"##\s*To-?dos\s*\n(.*?)(?:\n##|\Z)", notes or "", re.S | re.I)
    items = [re.sub(r"^\s*-\s*(\[ \]\s*)?", "", line).strip() for line in (m.group(1).splitlines() if m else [])]
    return [t for t in items if t and not t.lower().startswith("none")]


# ---------- tools ----------

def start_notes(a):
    global _session
    a = a or {}
    source = str(a.get("source") or "mic").lower()
    if source not in ("mic", "computer", "both"):
        source = "mic"
    course = _clean(a.get("course"))
    title = _clean(a.get("title")) or (f"{course} lecture" if course else
                                       "Call" if source != "mic" else "Lecture")
    with _lock:
        if _session and not _session.stop.is_set():
            return f"Already taking notes on '{_session.title}' ({_session.minutes} min so far)."
        folder = _folder_for(course)
        os.makedirs(folder, exist_ok=True)
        s = _Session(title, course, source, folder)
        readers = ([_mic_reader] if source in ("mic", "both") else []) + \
                  ([_speaker_reader] if source in ("computer", "both") else [])
        for fn in readers:
            s.threads.append(threading.Thread(target=_reader, args=(fn, s), daemon=True, name="notes-listen"))
        s.threads.append(threading.Thread(target=_worker, args=(s,), daemon=True, name="notes-write"))
        for t in s.threads:
            t.start()
        _session = s
    where = os.path.relpath(folder, os.path.dirname(school_folder()))
    what = {"mic": "with the mic", "computer": "to the computer's sound", "both": "to the mic and the computer"}[source]
    return (f"Taking notes on '{title}', listening {what}. The transcript is saved to {where} as it goes; "
            "say 'stop taking notes' when it's over and I'll write the summary and to-dos.")


def stop_notes(a=None):
    global _session
    with _lock:
        s, _session = _session, None
    if s is None:
        return "I'm not taking notes right now."
    s.stop.set()
    for t in s.threads:
        t.join(timeout=180)       # the last minute still has to be turned into text
    mins = max(1, round((datetime.now() - s.started).total_seconds() / 60))
    _last.update(transcript=s.transcript, notes=s.notes, title=s.title, course=s.course, started=s.started)
    if not os.path.exists(s.transcript):
        why = f" ({s.error})" if s.error else ""
        return f"Stopped after {mins} min, but I didn't catch any speech{why}, so there are no notes."
    try:
        notes = _write_notes(s.transcript, s.notes, s.title, s.course, s.started)
    except Exception as e:
        print(f"[notes] couldn't write the notes: {type(e).__name__}: {e}")
        if type(e).__name__ == "PaidNeeded":
            return (f"Stopped after {mins} min and saved the transcript. {e} "
                    "If he says yes, call summarize_notes.")
        return (f"Stopped after {mins} min and saved the transcript, but couldn't write the summary yet "
                f"({type(e).__name__}). Say 'summarize my last notes' later and I'll try again.")
    if notes is None:
        return f"Stopped after {mins} min; there was too little speech to make notes from."
    _open(s.notes)
    todos = _todos(notes)
    said = f" To-dos: {'; '.join(todos[:5])}." if todos else " No to-dos were mentioned."
    return f"Done: {mins} min of notes on '{s.title}' saved next to the transcript and opened.{said}"


def summarize_notes(a=None):
    """Make (or remake) the notes for the last session, or a transcript he names."""
    a = a or {}
    path = a.get("transcript") or _last.get("transcript")
    if not path:
        path = _latest_transcript()
    if not path or not os.path.exists(path):
        return "There's no saved transcript to summarize."
    notes_path = path.replace(" - transcript.txt", " - notes.md")
    title = _last.get("title") if path == _last.get("transcript") else \
        os.path.basename(path).replace(" - transcript.txt", "")[16:] or "Notes"
    try:
        notes = _write_notes(path, notes_path, title, _last.get("course", ""), _last.get("started"))
    except Exception as e:
        if type(e).__name__ == "PaidNeeded":
            return str(e)
        return f"Couldn't write the notes yet ({type(e).__name__}: {str(e)[:120]})."
    if notes is None:
        return "That transcript has too little in it to make notes from."
    _open(notes_path)
    todos = _todos(notes)
    return "Notes written and opened." + (f" To-dos: {'; '.join(todos[:5])}." if todos else "")


def notes_status(a=None):
    s = _session
    if s is None:
        return "Not taking notes right now." + (f" The last ones were '{_last['title']}'." if _last.get("title") else "")
    mins = round((datetime.now() - s.started).total_seconds() / 60)
    return f"Taking notes on '{s.title}' for {mins} min ({s.source})." + (f" Problem: {s.error}" if s.error else "")


def _latest_transcript():
    best = None
    for dirpath, _, names in os.walk(school_folder()):
        for n in names:
            if n.endswith(" - transcript.txt"):
                p = os.path.join(dirpath, n)
                if best is None or os.path.getmtime(p) > os.path.getmtime(best):
                    best = p
    return best


def _open(path):
    if os.name == "nt" and OPEN_WHEN_DONE:
        try:
            os.startfile(path)   # noqa: S606 - his own notes file
        except Exception:
            pass


SKILLS = [
    {
        "name": "start_notes",
        "description": ("Start taking notes on a lecture, class or meeting (Zoom, Teams): Hikari listens, keeps a live "
                        "transcript, and writes a summary and to-dos into Documents/School when stopped. "
                        "source: 'mic' for a class in the room (default), 'computer' for an online meeting or "
                        "lecture playing on the PC, 'both' for an online meeting where he talks too."),
        "parameters": {"type": "object", "properties": {
            "title": {"type": "string", "description": "Short name, e.g. 'Week 5 entropy' or 'Team meeting'."},
            "course": {"type": "string", "description": "The class, if it's a lecture (e.g. 'Thermo')."},
            "source": {"type": "string", "enum": ["mic", "computer", "both"]},
        }},
        "run": start_notes,
    },
    {
        "name": "stop_notes",
        "description": "Stop taking lecture/meeting notes and write the summary and to-dos.",
        "parameters": {"type": "object", "properties": {}},
        "run": stop_notes,
    },
    {
        "name": "summarize_notes",
        "description": "Write (or rewrite) the summary and to-dos for the last lecture/meeting transcript.",
        "parameters": {"type": "object", "properties": {}},
        "run": summarize_notes,
    },
    {
        "name": "notes_status",
        "description": "Whether Hikari is taking lecture/meeting notes now, and for how long.",
        "parameters": {"type": "object", "properties": {}},
        "run": notes_status,
    },
]
