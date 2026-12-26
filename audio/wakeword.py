"""Listens for "Hey Hikari" using openWakeWord (free, runs on the Pi),
and for just "Hikari" (WAKE_ON_NAME) with a two-step check: a short word said
on its own, with a pause before and after, is transcribed locally and wakes
him only if it was his name. Ordinary talking never gets transcribed."""
import collections
import difflib
import os
import re
import time

import numpy as np
import openwakeword
from openwakeword.model import Model

import config
import mic_health
import startup
from audio.recorder import CHUNK, is_speech

_t_load = time.perf_counter()


def _have_models() -> bool:
    """The wake word and its helper models are already downloaded."""
    folder = os.path.join(os.path.dirname(getattr(openwakeword, "__file__", "") or "."), "resources", "models")
    try:
        names = os.listdir(folder)
    except OSError:
        return False
    return (any(n.startswith(config.WAKE_WORD_MODEL) for n in names)
            and any(n.startswith("melspectrogram") for n in names)
            and any(n.startswith("embedding_model") for n in names))


if not _have_models():
    try:
        openwakeword.utils.download_models()  # one-time download (also the voice detector)
    except Exception as e:  # no internet: the copies already downloaded are used
        print(f"[wake] couldn't download wake word models ({type(e).__name__}); using the ones on disk")


def _options():
    """Extra checks openWakeWord has built in (github.com/dscripka/openWakeWord):
    - vad_threshold: a Silero voice detector must also hear speech, so TV, music
      and noise that happen to score high don't wake him.
    - Speex noise suppression (Linux/Pi, needs speexdsp-ns).
    - custom_verifier_models: a small model trained on *your* voice
      (python train_my_voice.py), so other people saying "Hey Hikari" don't."""
    models = [config.WAKE_WORD_MODEL] + custom_models()
    opts = {"wakeword_models": models, "inference_framework": "onnx"}
    if config.WAKE_VAD_THRESHOLD:
        opts["vad_threshold"] = config.WAKE_VAD_THRESHOLD
    if config.WAKE_NOISE_SUPPRESSION:
        try:
            import speexdsp_ns  # noqa: F401
            opts["enable_speex_noise_suppression"] = True
        except ImportError:
            print("[wake] noise suppression needs: pip install speexdsp-ns (Linux only)")
    return opts


def custom_models():
    """Trained "Hey Nour" / "Hey Hikari" models that are actually on disk."""
    return [p for p in (getattr(config, "CUSTOM_WAKE_WORDS", None) or []) if p and os.path.exists(p)]


def model_language(model_name: str):
    """'ar' for a Nour wake word, 'en' for Hikari, None for the others (Hey Hikari)."""
    low = (model_name or "").lower()
    if "nour" in low or "noor" in low:
        return "ar"
    if "hikari" in low:
        return "en"
    return None


def _switch_for(lang):
    if lang and getattr(config, "AUTO_LANGUAGE", True):
        from brain import language
        language.set_language(lang)


def _load():
    # Fresh options for each Model: openWakeWord rewrites the model list in place.
    try:
        model = Model(**_options())
    except Exception as e:
        if not custom_models():
            raise
        # A broken "Hey Nour"/"Hey Hikari" file must never stop him waking.
        print(f"[wake] couldn't load your own wake word models ({type(e).__name__}: {e}); "
              f"using {config.WAKE_WORD_MODEL} and his name only")
        config.CUSTOM_WAKE_WORDS = []
        model = Model(**_options())
    if config.WAKE_VERIFIER and os.path.exists(config.WAKE_VERIFIER):
        try:
            name = next(iter(model.models))  # "hey_jarvis"
            model = Model(**_options(), custom_verifier_models={name: config.WAKE_VERIFIER},
                          custom_verifier_threshold=config.WAKE_VERIFIER_THRESHOLD)
            print("[wake] only waking for your voice (memory/my_voice_verifier.pkl)")
        except Exception as e:  # e.g. scikit-learn missing
            print(f"[wake] couldn't load your-voice check ({e}); waking for anyone")
    return model


_model = _load()
startup.mark("wake word loaded", _t_load)


# "Third person in the room" (off by default, config.ROOM_CONTEXT): keep the
# last minute of sound heard while waiting, in memory only, so "Hikari, what
# do you think?" can use what was just being discussed. Idea from isair/jarvis.
_room = collections.deque(maxlen=max(1, int(getattr(config, "ROOM_CONTEXT_SECONDS", 60) * 16000 / CHUNK)))
WAKE_TAIL_CHUNKS = 20  # ~1.6 s: the "Hey Hikari" itself, left out


def take_room_audio():
    """The audio heard before the wake word (float32), then forgets it."""
    chunks = list(_room)[:-WAKE_TAIL_CHUNKS]
    _room.clear()
    if not chunks:
        return np.array([], dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


EN_NAMES = (r"(?:jarvis|jervis|jarvas|javis|jarvi|jarves|hikari|hikary|hikkari|hekari|hikaru|hikori|hakari|"
            r"ikari|hi kari|hey kari|hi cari|hi carrie|hey carrie|he kari|he carry|hecari|hickory)")
AR_NAMES = r"(?:nour|noor|nur|nuur|noure|noura|noir|نور|نوور)"
ARABIC_NAMES_EN = r"(?:هيكاري|هيكارى|هكاري|هيكارو)"
NAME = re.compile(r"^(?:(?:hey|hi|ok|okay|yo|oi|ya|يا|هاي)[ ,]+)?(" + EN_NAMES + "|" + AR_NAMES + "|"
                  + ARABIC_NAMES_EN + r")$")


def _clean(text):
    text = re.sub(r"[^a-z\u0620-\u064a ,]", "", (text or "").lower()).replace(",", " ")
    return re.sub(r"\s+", " ", text).strip()


def is_name(text: str) -> bool:
    """True if the transcript is just his name ("Hikari", "Nour?", "يا نور", "Hey Hikari.")."""
    return bool(NAME.match(_clean(text)))


def name_language(text: str):
    """'ar' if he was called Nour, 'en' if Hikari (or Hikari), None if it wasn't his name."""
    m = NAME.match(_clean(text))
    if not m:
        return None
    return "ar" if re.fullmatch(AR_NAMES, m.group(1)) else "en"


class NameSpotter:
    """Finds short words said on their own (pause, a word, pause), the shape of
    someone calling "Hikari". Feed it every 80 ms chunk; it returns that
    word's audio (int16) when one ends, else None."""
    def __init__(self):
        sec = 16000 / CHUNK  # chunks per second
        self.min_chunks = max(1, int(config.NAME_MIN_SECONDS * sec))
        self.max_chunks = max(self.min_chunks, int(config.NAME_MAX_SECONDS * sec))
        self.quiet_after = max(1, int(config.NAME_PAUSE_SECONDS * sec))
        self.quiet_before = max(1, int(config.NAME_PAUSE_SECONDS * sec))
        self.reset()

    def reset(self):
        self.speech, self.silence, self.quiet_run, self.too_long = [], 0, self.quiet_before, False
        self.last = self.pad = None

    def feed(self, chunk, speaking: bool):
        if speaking:
            if not self.speech:
                if self.quiet_run < self.quiet_before:  # no pause before it: part of a sentence
                    self.too_long = True
                self.pad = self.last
            self.speech.append(chunk)
            self.silence = 0
            if len(self.speech) > self.max_chunks:
                self.too_long = True
            self.quiet_run = 0
            self.last = chunk
            return None
        self.quiet_run += 1
        self.last = chunk
        if not self.speech:
            return None
        self.silence += 1
        self.speech.append(chunk)  # keep the word's tail
        if self.silence < self.quiet_after:
            return None
        word = self.speech[:-self.silence + 1] if self.silence > 1 else self.speech
        spoken = len(self.speech) - self.silence
        ok = not self.too_long and spoken >= self.min_chunks
        pad = self.pad
        self.speech, self.silence, self.too_long = [], 0, False
        if not ok:
            return None
        return np.concatenate(([pad] if pad is not None else []) + word)


# Common short words that only look like his names on paper: never a second opinion for him.
_NOT_NAMES = {"no", "now", "know", "new", "knew", "near", "nah", "more", "four", "for", "door", "car", "sorry",
              "carry", "hey", "hi", "okay", "ok", "oh", "yeah", "yes", "hello", "here", "sure", "right", "cool"}
_NAME_SOUNDS = ("hikari", "heykari", "hikary", "nour", "noor", "yanour", "heynour", "jarvis", "heyjarvis")


def sounds_like_his_name(text: str) -> bool:
    """Loose check for the no-hint second reading: his name, or close to it ("Hi Kari", "Noor", "Nora"),
    but not an everyday word like "no" or "now"."""
    if is_name(text):
        return True
    t = _clean(text)
    if not t or len(t.split()) > 3 or t in _NOT_NAMES:
        return False
    glued = t.replace(" ", "")
    return any(difflib.SequenceMatcher(None, glued, n).ratio() >= 0.7 for n in _NAME_SOUNDS)


last_wake = "model"  # how the last wake happened: "model" (Hey Hikari / Hey Jarvis) or "name" (just "Hikari")


def _heard_name(audio, quiet: bool = False) -> bool:
    """quiet: while he's talking the mic hears his own voice too ("Certainly,
    sir."); those checks aren't logged unless it really was his name.
    Two readings: with his names as the hint (spells them right), then, if that
    says it was his name, once more with no hint. The hint alone turned noise,
    "Hmm" and TV words into "Nour." and "Hikari." (Dec 8 log: about 15 false
    wakes a day), so both readings must agree. The small local model rarely spells
    "Hikari" or "Nour" without the hint though, so when they disagree Groq's big
    Whisper (no hint either) has the last word."""
    from audio import stt
    transcribe = stt.transcribe
    clip = audio.astype(np.float32) / 32768.0
    text = transcribe(clip, hints=False, name_check=True)
    named = is_name(text)
    plain = ""
    if named:
        plain = transcribe(clip, hints=False, name_check=True, name_hint=False)
        named = sounds_like_his_name(plain)
        if not named:
            lang = name_language(text)
            big = stt.name_second_opinion(clip, lang)
            named = is_name(big) if lang == "ar" else sounds_like_his_name(big)
            if big:
                plain = f"{plain} / Groq: {big}"
    if named:
        _switch_for(name_language(text))
    if config.WAKE_DEBUG or (text and (named or not quiet)):
        second = f" (without the hint: {plain!r}{'' if named else ', not his name'})" if is_name(text) else ""
        import lockin_link
        hide = lockin_link.matches(text)
        print(f"[wake] short word heard: {lockin_link.HIDDEN if hide else repr(text) + second}")
    return named


def wait_for_wake_word(stream, poll=None):
    """Blocks until the wake word is heard in WAKE_CONSECUTIVE_FRAMES frames in a row.
    Requiring a few frames filters out one-off spikes from TV, music or coughs.
    If poll() returns something (e.g. a message typed in the window), returns that."""
    global last_wake
    _model.reset()
    hits = 0
    spotter = NameSpotter() if config.WAKE_ON_NAME else None
    while True:
        if poll is not None:
            request = poll()
            if request:
                return request
        data, _ = stream.read(CHUNK)
        if mic_health.shared.chunk(1 if int(np.abs(data).max()) > mic_health.NEAR_SILENT else 0, CHUNK / config.SAMPLE_RATE) == "dead":
            return ("mic_dead", None)  # a minute of (near) silence: main switches mics
        if config.ROOM_CONTEXT:
            _room.append(data[:, 0].copy())
        if spotter is not None:
            word = spotter.feed(data[:, 0].copy(), is_speech(data[:, 0]))
            if word is not None and _heard_name(word):
                print("[wake] heard his name")
                _model.reset()
                last_wake = "name"
                return
        scores = _model.predict(data[:, 0])
        best = max(scores, key=scores.get)
        score = scores[best]
        if config.WAKE_DEBUG and score > 0.1:
            print(f"[wake] score {score:.2f} ({best})")
        if score > config.WAKE_THRESHOLD:
            hits += 1
            if hits >= config.WAKE_CONSECUTIVE_FRAMES:
                last_wake = "model"
                _switch_for(model_language(best))
                _model.reset()
                return
        else:
            hits = 0


def watch_for_interrupt(stream, stop_event, on_wake):
    """While Hikari is talking: listen for "Hey Hikari" and call on_wake() if heard.
    Uses a stricter threshold than normal, because the mic also picks up
    Hikari's own voice from the speaker. Returns when stop_event is set."""
    _model.reset()
    hits = 0
    # Just "Hikari" (said on its own) cuts in too, the way you'd say someone's name.
    spotter = NameSpotter() if config.WAKE_ON_NAME and getattr(config, "BARGE_IN_ON_NAME", True) else None
    if spotter is not None:
        # "Hikari" takes about half a second; his own phrases ("Certainly, sir.")
        # are longer, so they aren't even checked.
        spotter.max_chunks = min(spotter.max_chunks, max(spotter.min_chunks, int(0.8 * 16000 / CHUNK)))
    while not stop_event.is_set():
        data, _ = stream.read(CHUNK)
        if spotter is not None:
            word = spotter.feed(data[:, 0].copy(), is_speech(data[:, 0]))
            if word is not None and not stop_event.is_set() and _heard_name(word, quiet=True):
                print("[wake] heard his name while talking: stopping")
                _model.reset()
                on_wake()
                return
        score = max(_model.predict(data[:, 0]).values())
        if score > config.BARGE_IN_THRESHOLD:
            hits += 1
            if hits >= config.WAKE_CONSECUTIVE_FRAMES + 1:
                _model.reset()
                on_wake()
                return
        else:
            hits = 0
