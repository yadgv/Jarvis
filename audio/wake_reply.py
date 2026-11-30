"""What Hikari says when you call him: "Sir?", "Yes, sir?"... instead of a beep.

The clips are made once in the Hikari voice (Fish Audio) and kept in
memory/wake_replies, so answering is instant. Offline, or before they're
made, the local voice is used; if that isn't ready either, the old beep.
In game mode he just beeps (quieter, shorter, doesn't talk over the game).
"""
import hashlib
import os
import random
import re
import threading
import wave

import numpy as np
import sounddevice as sd

import config

PHRASES = ("Sir?", "Yes, sir?", "At your service, sir.", "Yes?", "I'm listening, sir.", "How can I help, sir?")
ARABIC_PHRASES = ("نعم؟", "تفضل.", "أنا هنا، تفضل.", "نعم، كيف أقدر أساعدك؟", "سمعتك، تفضل.")
CACHE_DIR = os.path.join(config.MEMORY_DIR, "wake_replies")

_clips = {}            # phrase -> (int16 audio, rate)
_key = None            # the voice the clips were made in
_busy = threading.Lock()
_last = None
_echo = False          # a reply was just said: the mic heard it too


def phrases(lang: str = None):
    """The replies for the language he's speaking now (Nour answers in Arabic)."""
    from brain import language
    if (lang or language.current()) == "ar":
        return tuple(getattr(config, "WAKE_REPLIES_AR", None) or ARABIC_PHRASES)
    return tuple(getattr(config, "WAKE_REPLIES", None) or PHRASES)


def all_phrases():
    return phrases("en") + phrases("ar")


def _voice_key():
    from brain import settings
    voices = getattr(config, "VOICES", {}) or {}
    return f"{settings.voice_id()}|{voices.get(getattr(config, 'ARABIC_VOICE', 'nour'), '')}|{settings.speed()}"


def _path(phrase, key):
    return os.path.join(CACHE_DIR, hashlib.sha1(f"{key}|{phrase}".encode()).hexdigest()[:16] + ".wav")


def _load(path):
    with wave.open(path, "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16), w.getframerate()


def _save(path, audio, rate):
    os.makedirs(CACHE_DIR, exist_ok=True)
    tmp = path + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(audio.astype(np.int16).tobytes())
    os.replace(tmp, path)


def _fish(phrase):
    from audio import tts
    from brain import network
    if not (tts._fish_ok and network.online()):
        return None
    try:
        r = tts._fish_request(phrase, stream=False)
        r.raise_for_status()
        audio = np.frombuffer(r.content, dtype=np.int16)
        return (audio, tts.FISH_RATE) if audio.size else None
    except Exception as e:
        print(f"[wake reply] Fish Audio failed for {phrase!r} ({e})")
        return None


def prepare():
    """Load or make the clips (run in the background; safe to call again)."""
    global _key
    if not _busy.acquire(blocking=False):
        return
    try:
        key = _voice_key()
        clips = {}
        for phrase in all_phrases():
            path = _path(phrase, key)
            try:
                if os.path.exists(path):
                    clips[phrase] = _load(path)
                    continue
            except Exception:
                pass
            got = _fish(phrase)
            if got:
                _save(path, *got)
            else:
                from audio import tts
                got = tts._synth_local(phrase)  # not saved: Fish is tried again next start
            if got:
                clips[phrase] = got
        _clips.clear()
        _clips.update(clips)
        _key = key
        print(f"[wake reply] {len(clips)} replies ready")
    except Exception as e:
        print(f"[wake reply] couldn't prepare ({e})")
    finally:
        _busy.release()


def start():
    threading.Thread(target=prepare, daemon=True, name="wake-replies").start()


def _game_on():
    try:
        from skills import modes
        return modes.game_on()
    except Exception:
        return False


def pick():
    """A clip to say now (not the same as last time), or None to beep instead."""
    global _last
    if _key != _voice_key():
        start()  # voice or speed changed: remake them, beep meanwhile if none
    mine = [p for p in phrases() if p in _clips]
    choices = [p for p in mine if p != _last] or mine
    if not choices:
        return None
    _last = random.choice(choices)
    return _clips[_last]


def play() -> float:
    """Say a short reply without waiting. Returns its length (0 = didn't, beep instead)."""
    if not getattr(config, "WAKE_REPLY", True) or _game_on():
        return 0.0
    clip = pick()
    if clip is None:
        return 0.0
    global _echo
    audio, rate = clip
    _echo = True
    sd.play(audio, rate)  # doesn't wait: recording starts straight away
    return audio.size / rate + 0.15


def _words(text):
    return re.sub(r"[^a-z' \u0620-\u064a]+", " ", (text or "").lower()).split()


def strip_echo(text: str) -> str:
    """The mic keeps running while Hikari says "Yes, sir?", so Whisper hears it
    too ("Yes, sir? Turn on the lights"). Drop it from the start of what he
    heard right after a reply. Only once, so a later "yes" is kept."""
    global _echo
    if not _echo:
        return text
    _echo = False
    said = _words(text)
    for phrase in sorted(phrases(), key=lambda p: -len(_words(p))):
        w = _words(phrase)
        if w and said[:len(w)] == w:
            m = re.match(r"\W*" + r"\W+".join(re.escape(x) for x in w) + r"\b\W*", text, re.I)
            if m:
                return text[m.end():].strip()
    return text


def clear():
    global _echo
    _echo = False
