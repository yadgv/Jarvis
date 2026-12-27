"""Speech-to-text: English on this PC's NVIDIA GPU first (audio/gpu_stt.py), else Groq's free whisper-large-v3
(STT_ENGINE "cloud"),
Cohere's Arabic model for Arabic, faster-whisper locally when offline or out of quota."""
import re
import threading
import time

import numpy as np
from faster_whisper import WhisperModel

import config
import mishears
import startup
from audio import gpu_stt


def _load_one(name):
    """Use the copy already on disk first, so starting with no internet doesn't
    wait on a download check; download it only if it isn't there yet."""
    opts = dict(device=config.WHISPER_DEVICE, compute_type=config.WHISPER_COMPUTE)
    threads = int(getattr(config, "WHISPER_THREADS", 0) or 0)
    if threads:
        opts["cpu_threads"] = threads
    try:
        return WhisperModel(name, local_files_only=True, **opts)
    except Exception:
        return WhisperModel(name, **opts)


def _load():
    """The chosen model, else the smaller fallback (say the bigger one can't be
    downloaded right now): hearing a bit worse beats not hearing at all."""
    try:
        return _load_one(config.WHISPER_MODEL)
    except Exception as e:
        backup = getattr(config, "WHISPER_FALLBACK_MODEL", "")
        if not backup or backup == config.WHISPER_MODEL:
            raise
        print(f"[stt] couldn't load {config.WHISPER_MODEL} ({type(e).__name__}); using {backup}")
        return _load_one(backup)


VOCAB_FILE = "vocab.json"


def words() -> list:
    """His words Whisper should expect: config.STT_WORDS, ones he taught
    ("learn the word ..."), and his Canvas class names."""
    found = list(getattr(config, "STT_WORDS", []) or [])
    try:
        from brain import memory
        learned = memory._read(VOCAB_FILE, [])
        found += [w for w in learned if isinstance(w, str)] if isinstance(learned, list) else []
        canvas = memory._read("canvas.json", {})
        if isinstance(canvas, dict):
            found += [n for n in canvas.get("course_names", []) if isinstance(n, str)]
    except Exception:
        pass
    seen, out = set(), []
    for w in found:
        w = " ".join(w.split())[:60]
        if w and w.lower() not in seen:
            seen.add(w.lower())
            out.append(w)
    return out


def hint() -> str:
    """Whisper's initial prompt: it reads like earlier text, so the words in it
    come out spelled right instead of as sound-alikes ("bare book" -> breadboard).
    Kept short: Whisper only looks at the last ~220 tokens of it anyway."""
    vocab = words()
    if not vocab:
        return ""
    text = ""
    for w in vocab:
        if len(text) + len(w) > 600:
            break
        text += (", " if text else "") + w
    return f"Talking to {_name()} about {text}."


def _name():
    return getattr(config, "NAME_EN", "Hikari")


_model = None
_ready = threading.Event()


def _load_and_warm():
    """In the background, so Hikari is up while the model loads. Warming up
    once means the first real question isn't slow."""
    global _model
    t = time.perf_counter()
    try:
        _model = _load()
        list(_model.transcribe(np.random.uniform(-0.01, 0.01, 16000).astype(np.float32),
                               language="en", beam_size=1)[0])
    except Exception as e:
        print(f"[stt] {type(e).__name__}: {e}")
    finally:
        _ready.set()
        startup.mark("speech recognition (Whisper) loaded", t)


threading.Thread(target=_load_and_warm, daemon=True, name="whisper-load").start()


def _model_retry():
    global _model
    _model = _load()


LANGUAGES = ("en", "ar")
last_language = "en"   # what the last thing heard was spoken in


def _english_only() -> bool:
    name = str(getattr(_model, "model_name", "") or config.WHISPER_MODEL)
    return name.endswith(".en")


def _pick_language(info):
    """Whisper's guess, kept to English or Arabic: noise or an accent sometimes
    reads as Urdu, Persian or Welsh, which would come out in the wrong script."""
    guess = getattr(info, "language", None)
    if guess in LANGUAGES:
        return guess
    probs = dict(getattr(info, "all_language_probs", None) or [])
    if probs:
        return max(LANGUAGES, key=lambda l: probs.get(l, 0.0))
    from brain import language
    return language.current()


NAME_PROMPT = "Hikari? Nour? Hey Hikari. Ya Nour."


NAME_MAX_NO_SPEECH = 0.6  # Whisper's own "that was probably not speech" above this: not his name


def transcribe(audio, hints: bool = True, name_check: bool = False, name_hint: bool = True) -> str:
    """What was said (_hear), with the word hint cut out if Whisper repeated it, and commands it's known to
    mishear put right ("Walmart. Walmart." -> "Wall mode.")."""
    text = _hear(audio, hints, name_check, name_hint)
    if not hints or not text:
        return text
    text = mishears.strip_hint(text, _name(), words())
    right = mishears.fix(text)
    if right != text:
        print(f"[stt] heard {text!r}, taken as {right!r}")
    return right


def _hear(audio, hints, name_check, name_hint) -> str:
    """hints=False for the "was that his name?" check, where hinting "Hikari"
    would make other short words sound like it. name_hint=False reads the same
    short word with no hint at all (the second opinion: the hint alone made
    noise and other words come out as "Nour." / "Hikari." in Dec 8's log)."""
    if len(audio) == 0:
        return ""
    if not _ready.is_set():
        print("[stt] still loading the speech model, one moment")
        _ready.wait(120)
    if _model is None:
        _model_retry()
    global last_language
    opts = dict(language=None, beam_size=max(1, int(getattr(config, "WHISPER_BEAM_SIZE", 1))),
                vad_filter=True, without_timestamps=True, condition_on_previous_text=False,
                # keep a little sound either side of each stretch of speech, so a
                # quiet last word isn't trimmed off ("...the whiteboard" -> "...the")
                vad_parameters={"speech_pad_ms": 400})
    prompt = hint() if hints else ""
    if name_check:
        # "Was that his name?": one short word. Read it in English letters with
        # his names as the hint, so "Hikari" and "Nour" come out spelled right
        # (with no hint and auto language, a lone "Hikari" was heard as
        # Japanese, "Hi Carrie" or "Ikari").
        opts["language"] = "en"
        if name_hint:
            opts["initial_prompt"] = NAME_PROMPT
        try:
            segments, _ = _model.transcribe(audio, **opts)
            segments = list(segments)
            if any((getattr(s, "no_speech_prob", 0) or 0) > NAME_MAX_NO_SPEECH for s in segments):
                return ""
            return " ".join(s.text.strip() for s in segments).strip()
        except TypeError:
            segments, _ = _model.transcribe(audio, language="en", beam_size=1, vad_filter=True)
            return " ".join(s.text.strip() for s in segments).strip()
    gpu = _gpu_first(audio, prompt) if hints else None
    if gpu is not None and gpu.sure:
        last_language = "en"
        if gpu.text:
            print("[stt] heard English (GPU)")
        return gpu.text
    cloud = _cloud_first(audio, prompt) if hints else None
    if cloud is not None:
        text, last_language = cloud
        if text:
            print(f"[stt] heard {'Arabic' if last_language == 'ar' else 'English'} (cloud)")
        return text
    if gpu is not None:   # Arabic (or maybe) with no cloud: the GPU's large model still beats the small one
        last_language = "ar" if _has_arabic(gpu.text) else "en"
        return gpu.text
    if _english_only() or not getattr(config, "AUTO_LANGUAGE", True):
        from brain import language
        opts["language"] = "en" if _english_only() else language.current()
    if prompt and opts["language"] != "ar":
        opts["initial_prompt"] = prompt
    try:
        segments, info = _model.transcribe(audio, **opts)
        lang = opts["language"] or _pick_language(info)
        if opts["language"] is None and (lang != getattr(info, "language", lang)
                                         or (lang == "ar" and "initial_prompt" in opts)):
            # Heard as another language (read it again as English or Arabic), or
            # Arabic with the English word hint (drop it). Segments are only
            # decoded when read, so this costs just the quick language check.
            opts["language"] = lang
            if lang == "ar":
                opts.pop("initial_prompt", None)
            segments, info = _model.transcribe(audio, **opts)
        last_language = lang
        text = " ".join(s.text.strip() for s in segments).strip()
    except TypeError:   # an older faster-whisper without some option: the plain way
        lang = opts["language"]
        segments, info = _model.transcribe(audio, language=lang, beam_size=1, vad_filter=True)
        lang = lang or _pick_language(info)
        last_language = lang
        text = " ".join(s.text.strip() for s in segments).strip()
    if hints and _maybe_arabic(lang, info):
        # The small local model hears Arabic (and dialects) poorly: ask Groq's
        # free large Whisper, which is far better at it.
        better = _cohere_arabic(audio) or _cloud_transcribe(audio)
        if better:
            text = better
            last_language = "ar" if _has_arabic(better) else "en"
    if text:
        print(f"[stt] heard {'Arabic' if last_language == 'ar' else 'English'}")
    return text


GROQ_STT = "https://api.groq.com/openai/v1/audio/transcriptions"


def _has_arabic(text):
    return bool(re.search(r"[\u0620-\u064a]", text or ""))


def _maybe_arabic(lang, info) -> bool:
    """Arabic, or English the model wasn't sure about while Arabic was close."""
    if lang == "ar":
        return True
    probs = dict(getattr(info, "all_language_probs", None) or [])
    return probs.get("ar", 0.0) >= 0.15


def _wav(audio) -> bytes:
    import io
    import wave
    pcm = (np.clip(np.asarray(audio, dtype=np.float32), -1, 1) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


_rest = {"groq": 0.0, "groq_turbo": 0.0, "cohere": 0.0}   # said 429 (free quota used up): skip it until then
_LANG_NAMES = {"english": "en", "arabic": "ar", "en": "en", "ar": "ar"}


_strikes = {"groq": 0, "groq_turbo": 0, "cohere": 0}   # 429s in a row: each rests twice as long
REST_MAX = 3600.0


def _note_429(name, r):
    """A 429 (free quota used up): rest for its retry-after, doubled on each 429 in a row, so a used-up
    daily quota isn't asked again every few seconds. Local Whisper hears him meanwhile; said once."""
    if r.status_code != 429:
        return
    try:
        wait = float(r.headers.get("retry-after") or 60)
    except (TypeError, ValueError):
        wait = 60.0
    _strikes[name] = _strikes.get(name, 0) + 1
    wait = min(max(wait, 10.0) * 2 ** min(_strikes[name] - 1, 6), REST_MAX)
    _rest[name] = time.time() + wait
    until = time.strftime("%I:%M %p", time.localtime(_rest[name])).lstrip("0")
    print(f"[stt] {name} speech-to-text rate-limited (free quota): using local Whisper until about {until}")


def _ok(name):
    _strikes[name] = 0


QUIET_RMS = 0.004   # float audio quieter than this throughout is silence/hum: local VAD only, no cloud call


def _quiet(audio) -> bool:
    """Nothing but room hum: not worth a cloud call (local Whisper's VAD drops it for free)."""
    a = np.asarray(audio, dtype=np.float32)
    if a.size == 0:
        return True
    if np.abs(a).max() > 1.5:   # int16 samples
        a = a / 32768.0
    return float(np.sqrt(np.mean(a * a))) < QUIET_RMS and float(np.abs(a).max()) < 0.05


def _groq(audio, prompt="", language=None):
    """(text, language code or None) from Groq's free large Whisper, or None
    when there's no key, no internet, quota rest or an error. On large-v3's 429,
    whisper-large-v3-turbo (its own free quota; the Nanos share this key) answers."""
    key = getattr(config, "GROQ_API_KEY", None)
    main = getattr(config, "CLOUD_STT_MODEL", "whisper-large-v3")
    models = [m for m in dict.fromkeys([main, "whisper-large-v3-turbo"])
              if time.time() >= _rest.get("groq" if m == main else "groq_turbo", 0.0)]
    if not key or not models:
        return None
    try:
        import requests
        from brain import network
        if not network.online():
            return None
        for model in models:
            data = {"model": model, "temperature": "0", "response_format": "verbose_json"}
            if prompt:
                data["prompt"] = prompt
            if language:
                data["language"] = language
            r = requests.post(GROQ_STT, timeout=(3, 10), headers={"Authorization": f"Bearer {key}"},
                              files={"file": ("speech.wav", _wav(audio), "audio/wav")}, data=data)
            if not r.ok:
                print(f"[stt] Groq Whisper ({model}) {r.status_code}: {r.text[:100]}")
                _note_429("groq" if model == main else "groq_turbo", r)
                if r.status_code == 429:
                    continue
                return None
            if model == main:
                _ok("groq")
            body = r.json()
            text = (body.get("text") or "").strip()
            lang = _LANG_NAMES.get(str(body.get("language") or "").lower())
            if _has_arabic(text):
                lang = "ar"
            return text, lang or language
        return None
    except Exception as e:
        print(f"[stt] Groq Whisper failed ({type(e).__name__}); using local Whisper")
        return None


NAME_CLOUD_HOUR = 40   # name checks an hour that may use Groq (its turbo model has its own free quota)
_name_asks = []


def name_second_opinion(audio, lang="en") -> str:
    """A short word the small local model reads as his name only when hinted, read by Groq's big Whisper with no
    hint. '' when it can't be asked. lang "ar" for Nour: read as English, that word comes out as "No."."""
    if gpu_stt.ready():   # the same turbo model as Groq's, here
        got = gpu_stt.hear(np.asarray(audio, dtype=np.float32), "", lang, wait=2.0)
        if got is not None:
            return got.text
    key = getattr(config, "GROQ_API_KEY", None)
    now = time.time()
    _name_asks[:] = [t for t in _name_asks if now - t < 3600]
    if (not key or str(getattr(config, "STT_ENGINE", "cloud")).lower() != "cloud" or now < _rest["groq_turbo"]
            or len(_name_asks) >= NAME_CLOUD_HOUR or _quiet(audio)):
        return ""
    try:
        import requests
        from brain import network
        if not network.online():
            return ""
        _name_asks.append(now)
        r = requests.post(GROQ_STT, timeout=(2, 3), headers={"Authorization": f"Bearer {key}"},
                          files={"file": ("speech.wav", _wav(audio), "audio/wav")},
                          data={"model": "whisper-large-v3-turbo", "temperature": "0", "language": lang})
        if not r.ok:
            _note_429("groq_turbo", r)
            return ""
        _ok("groq_turbo")
        return (r.json().get("text") or "").strip()
    except Exception as e:
        print(f"[stt] name check by Groq failed ({type(e).__name__})")
        return ""


def _gpu_first(audio, prompt):
    """gpu_stt.hear() for one request, or None (no GPU, or it's busy)."""
    if not gpu_stt.ready():
        return None
    forced = None
    if not getattr(config, "AUTO_LANGUAGE", True):
        from brain import language
        forced = language.current()
    return gpu_stt.hear(np.asarray(audio, dtype=np.float32), prompt, forced)


def _cloud_first(audio, prompt):
    """STT_ENGINE "cloud": Groq's free whisper-large-v3 hears far better than the
    small local model, and is usually quicker on a PC CPU. Arabic then goes to
    Cohere's Arabic model when COHERE_API_KEY is set. None = use local Whisper."""
    if str(getattr(config, "STT_ENGINE", "cloud")).lower() != "cloud" or _quiet(audio):
        return None
    from brain import language
    forced = None if getattr(config, "AUTO_LANGUAGE", True) else language.current()
    # The English word hint pulls Arabic toward English letters: skip it while he speaks Arabic.
    use_prompt = "" if "ar" in (forced, language.current()) else prompt
    got = _groq(audio, use_prompt, forced)
    if got is None:
        return None
    text, lang = got
    if text and lang not in LANGUAGES:
        # Noise or an accent read as another language: once more as the current one.
        again = _groq(audio, use_prompt if language.current() != "ar" else "", language.current())
        if again is None:
            return None
        text, lang = again
    lang = lang if lang in LANGUAGES else language.current()
    if lang == "ar" and text:
        text = _cohere_arabic(audio) or text
    return text, lang


COHERE_STT = "https://api.cohere.com/v2/audio/transcriptions"


def _cohere_arabic(audio) -> str:
    """Cohere's free (trial key, ~1000 a month) Arabic model: Arabic dialects and
    Arabic-English mixing, about 30% fewer errors than large Whisper. '' if unset or failing."""
    key = getattr(config, "COHERE_API_KEY", None)
    if not key or not getattr(config, "ARABIC_CLOUD_STT", True) or time.time() < _rest["cohere"]:
        return ""
    try:
        import requests
        from brain import network
        if not network.online():
            return ""
        r = requests.post(COHERE_STT, timeout=(3, 10), headers={"Authorization": f"Bearer {key}"},
                          files={"file": ("speech.wav", _wav(audio), "audio/wav")},
                          data={"model": getattr(config, "COHERE_STT_MODEL", "cohere-transcribe-arabic-07-2026"),
                                "language": "ar", "temperature": "0"})
        if not r.ok:
            print(f"[stt] Cohere {r.status_code}: {r.text[:100]}")
            _note_429("cohere", r)
            return ""
        _ok("cohere")
        return (r.json().get("text") or "").strip()
    except Exception as e:
        print(f"[stt] Cohere failed ({type(e).__name__})")
        return ""


def _cloud_transcribe(audio) -> str:
    """Groq's whisper-large-v3-turbo (free with GROQ_API_KEY), language
    detected by it. '' when there's no key, no internet or it fails."""
    key = getattr(config, "GROQ_API_KEY", None)
    if not key or not getattr(config, "ARABIC_CLOUD_STT", True) or time.time() < _rest["groq"]:
        return ""
    try:
        import requests
        from brain import network
        if not network.online():
            return ""
        r = requests.post(GROQ_STT, timeout=(3, 15), headers={"Authorization": f"Bearer {key}"},
                          files={"file": ("speech.wav", _wav(audio), "audio/wav")},
                          data={"model": getattr(config, "CLOUD_STT_MODEL", "whisper-large-v3"),
                                "temperature": "0"})
        if not r.ok:
            print(f"[stt] Groq Whisper {r.status_code}: {r.text[:100]}")
            _note_429("groq", r)
            return ""
        _ok("groq")
        return (r.json().get("text") or "").strip()
    except Exception as e:
        print(f"[stt] Groq Whisper failed ({type(e).__name__}); using the local result")
        return ""
