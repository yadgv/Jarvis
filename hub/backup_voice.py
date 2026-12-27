"""The voice for when Fish Audio is down: Piper's British "alan", natural and offline, run by sherpa-onnx.

The Piper program itself needs glibc 2.29 and the Nanos (JetPack 4) have 2.27, so until Dec 21 it never ran and
espeak-ng (the robot voice) spoke instead. sherpa-onnx runs the same voice on the Nano: ~6 s to load the first
time, then about half as long as the speech itself; ~200 MB of RAM once it has spoken. Below 2.0 only: 2.x
dropped the text-to-sounds part these voices need. install() fetches it all by itself. Python 3.8."""
import hashlib
import importlib.util
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import threading

import numpy as np

DIR = os.path.join(os.path.expanduser("~/.jarvis-hub"), "voice")
NAME = "vits-piper-en_GB-alan-medium"
URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/" + NAME + ".tar.bz2"
SHA256 = "a48d4017da0f77668b27bed63fe6e04dd64c6397e1fadad4f460efb0ef7c9012"
PACKAGE = "sherpa-onnx==1.13.8"
RATE = 22050

_lock = threading.Lock()
_tts = []      # the loaded voice
_broken = []   # it failed to load or speak: don't try again this run


def _model(name):
    return os.path.join(DIR, NAME, name)


def installed():
    return os.path.exists(_model("tokens.txt")) and importlib.util.find_spec("sherpa_onnx") is not None


def _load():
    import sherpa_onnx as so
    vits = so.OfflineTtsVitsModelConfig(model=_model("en_GB-alan-medium.onnx"), tokens=_model("tokens.txt"),
                                        data_dir=_model("espeak-ng-data"))
    return so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=vits, num_threads=3)))


def sentences(text):
    """Pieces to speak one after another; very short ones ("Yes, sir.") stay with the next."""
    out = []
    for part in re.split(r"(?<=[.!?])\s+", (text or "").strip()):
        if out and len(out[-1]) < 25:
            out[-1] += " " + part
        else:
            out.append(part)
    return out


def warm(log=print):
    """Load the voice now (~6 s), so the first reply without internet doesn't wait for it."""
    pcm("Yes, sir.", log)


def pcm(text, log=print):
    """Text -> 16-bit mono PCM at RATE, or None if it isn't installed or doesn't work."""
    if _broken or not installed():
        return None
    try:
        with _lock:
            if not _tts:
                _tts.append(_load())
            samples = np.asarray(_tts[0].generate(text).samples, dtype=np.float32)
        if not len(samples):
            return None  # nothing it can say (only symbols, another script)
        return (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
    except Exception as e:
        log("backup voice failed ({}: {})".format(type(e).__name__, e))
        _broken.append(1)
        return None


def install(log=print):
    """Fetch the voice (~65 MB) and sherpa-onnx (~50 MB) when missing. True if it's ready. Nanos only."""
    if installed():
        return True
    if platform.machine() != "aarch64":
        return False
    import requests
    log("backup voice: installing (a minute or two)")
    tmp = os.path.join(DIR, "new")
    try:
        if importlib.util.find_spec("sherpa_onnx") is None:
            r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--only-binary", ":all:", PACKAGE],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1200)
            if r.returncode:
                log("backup voice: pip failed: " + r.stdout.decode(errors="ignore")[-200:])
                return False
            importlib.invalidate_caches()
        if not os.path.exists(_model("tokens.txt")):
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp)
            path, sha = os.path.join(tmp, "voice.tar.bz2"), hashlib.sha256()
            with requests.get(URL, stream=True, timeout=(10, 60)) as r, open(path, "wb") as f:
                r.raise_for_status()
                for part in r.iter_content(1 << 16):
                    sha.update(part)
                    f.write(part)
            if sha.hexdigest() != SHA256:
                log("backup voice: the download is damaged, trying again next start")
                return False
            with tarfile.open(path) as t:  # our pinned archive (hash checked above)
                t.extractall(tmp)
            shutil.rmtree(os.path.join(DIR, NAME), ignore_errors=True)
            os.replace(os.path.join(tmp, NAME), os.path.join(DIR, NAME))
        log("backup voice: ready" if installed() else "backup voice: still not importable")
        return installed()
    except Exception as e:  # no internet, no disk: the robot voice stays the backup
        log("backup voice: install failed ({}: {})".format(type(e).__name__, e))
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":  # install_nano.sh; exit 0 when it can speak
    sys.exit(0 if install() and len(pcm("Testing, sir.") or b"") > 1000 else 1)
