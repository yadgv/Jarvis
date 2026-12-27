"""English hearing on this PC's NVIDIA GPU: Whisper large-v3-turbo, about 1.2 GB of video memory.

Used first by audio/stt.py (this PC) and by the room hub (POST /stt in room_hub.py), so his English doesn't use
Groq's free quota. Groq stays the backup: hear() returns None whenever the GPU can't help (no NVIDIA card, model
still loading, video memory full, a game keeping it slow). Arabic goes to the cloud models, which hear it better.

Needs, once:  python3.13 -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"
(the model, ~1.6 GB, downloads by itself the first time). Off: GPU_STT = False in config.py.
"""
import collections
import ctypes
import glob
import os
import subprocess
import sys
import threading
import time

import numpy as np

import config

Heard = collections.namedtuple("Heard", "text language sure")   # sure=False: Arabic, or might be

LANGUAGES = ("en", "ar")
MIN_FREE_MB = 1800     # don't load into a card a game has nearly filled
WAIT = 4.0             # seconds for an answer (normally under 1); then the cloud is asked instead
REST = 300.0           # after a slow or failed answer, leave the GPU alone this long
RETRY = 300.0          # how often to look again for enough free video memory
ARABIC_MAYBE = 0.15    # "Arabic was close": let the cloud decide

_model = None
_rest_until = 0.0
_started = False
_busy = threading.Lock()   # one clip at a time (this PC's mic and the hub share the model)


def _add_dlls():
    """pip puts NVIDIA's CUDA files where Windows doesn't look: load them by full path. False if missing."""
    if sys.platform != "win32":
        return True
    try:
        import nvidia
    except ImportError:
        return False
    found = [d for base in nvidia.__path__ for d in glob.glob(os.path.join(base, "*", "bin"))]
    for d in found:
        os.add_dll_directory(d)
    try:
        for name in ("cublas64_12.dll", "cudnn64_9.dll"):
            ctypes.CDLL(name)
    except OSError:
        return False
    return True


def free_mb():
    """Free video memory in MB, or None when it can't be read."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return int(out.split()[0])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def _load():
    from faster_whisper import WhisperModel
    name = getattr(config, "GPU_STT_MODEL", "large-v3-turbo")
    opts = dict(device="cuda", compute_type="int8_float16")
    try:
        model = WhisperModel(name, local_files_only=True, **opts)
    except Exception:
        model = WhisperModel(name, **opts)   # not downloaded yet
    list(model.transcribe(np.random.uniform(-0.01, 0.01, 16000).astype(np.float32),
                          language="en", beam_size=1)[0])   # warm up: the first one is slow
    return model


def _keep_loaded():
    """Load when there's room, and again after a rest if it was dropped."""
    global _model, _rest_until
    said = False
    while True:
        if _model is None and time.time() >= _rest_until:
            free = free_mb()
            if free is not None and free < MIN_FREE_MB:
                if not said:
                    print(f"[stt] GPU hearing waits: only {free} MB of video memory free (cloud meanwhile)")
                    said = True
            else:
                t = time.perf_counter()
                try:
                    _model = _load()
                    said = False
                    print(f"[stt] GPU hearing ready ({time.perf_counter() - t:.0f}s)")
                except Exception as e:
                    _rest_until = time.time() + REST
                    print(f"[stt] GPU hearing didn't load ({type(e).__name__}: {str(e)[:120]}); cloud instead")
        time.sleep(RETRY if _model is None else 30)


def start():
    """Load the model in the background. Called by main.py only, so tests never touch the GPU."""
    global _started
    if _started or not getattr(config, "GPU_STT", True) or free_mb() is None:   # no NVIDIA card
        return
    _started = True
    if not _add_dlls():
        print('[stt] GPU hearing is off: python3.13 -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"')
        return
    threading.Thread(target=_keep_loaded, daemon=True, name="gpu-stt").start()


def ready() -> bool:
    return _model is not None and time.time() >= _rest_until


def _rest(why):
    """Leave the GPU alone for a while and give its memory back."""
    global _model, _rest_until
    _model, _rest_until = None, time.time() + REST
    print(f"[stt] GPU hearing rests {REST / 60:.0f} min ({why}); cloud meanwhile")


def _read(model, audio, prompt, language):
    opts = dict(beam_size=1, vad_filter=True, without_timestamps=True, condition_on_previous_text=False,
                vad_parameters={"speech_pad_ms": 400})
    if prompt and language != "ar":
        opts["initial_prompt"] = prompt
    segments, info = model.transcribe(audio, language=language, **opts)
    lang, sure = language or info.language, True
    if language is None:
        probs = dict(info.all_language_probs or [])
        if lang not in LANGUAGES:   # noise or an accent read as Welsh or Urdu: English or Arabic, whichever is closer
            lang = max(LANGUAGES, key=lambda l: probs.get(l, 0.0))
        sure = lang == "en" and probs.get("ar", 0.0) < ARABIC_MAYBE
        if lang != info.language or (lang == "ar" and prompt):
            if lang == "ar":
                opts.pop("initial_prompt", None)
            segments, info = model.transcribe(audio, language=lang, **opts)
    else:
        sure = language == "en"
    # segments are decoded only as they're read
    return Heard(" ".join(s.text.strip() for s in segments).strip(), lang, sure)


def hear(audio, prompt="", language=None, wait=WAIT):
    """Heard(text, language, sure), or None when the GPU can't answer in time. Text '' = no speech in it."""
    model = _model
    if model is None or not ready() or len(audio) == 0:
        return None
    end = time.monotonic() + wait
    if not _busy.acquire(timeout=wait):
        return None
    box = {}
    done = threading.Event()

    def work():
        try:
            box["heard"] = _read(model, audio, prompt, language)
        except Exception as e:
            box["error"] = f"{type(e).__name__}: {str(e)[:80]}"
        finally:
            _busy.release()
            done.set()

    threading.Thread(target=work, daemon=True, name="gpu-stt-read").start()
    if not done.wait(max(0.5, end - time.monotonic())):
        _rest("too slow, the GPU is busy")
        return None
    if "error" in box:
        _rest(box["error"])
        return None
    return box["heard"]
