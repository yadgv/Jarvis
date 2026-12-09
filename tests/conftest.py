"""Test setup: stub out audio and API libraries so tests run anywhere,
without a microphone, speakers, models or network."""
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")


def _stub(name, **attrs):
    if name in sys.modules:
        return
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod


class _Whisper:
    def __init__(self, *a, **k):
        pass

    def transcribe(self, *a, **k):
        return iter([]), None


_stub("sounddevice", play=lambda *a, **k: None, wait=lambda: None, InputStream=object)
_stub("faster_whisper", WhisperModel=_Whisper)
_stub("anthropic", Anthropic=lambda **k: None)

import config  # noqa: E402
import tempfile  # noqa: E402

# Never touch the real memory/ folder (his conversation history, settings, keys).
# Set before other modules import, so paths they build at import time are safe too;
# each test then gets its own empty folder (private_memory below).
config.MEMORY_DIR = tempfile.mkdtemp(prefix="hikari-test-memory-")
config.WAKE_VERIFIER = os.path.join(config.MEMORY_DIR, "my_voice_verifier.pkl")

config.MODE = "enter"  # main.py then skips loading the wake-word model
config.SMART_TURN = False  # tests that want it patch audio.smart_turn
config.DUCK_APPS = []
config.AUTO_MEMORY = False  # tests that want it turn it on
config.ASK_BEFORE_PAID = False  # tests that want the "use Claude?" question turn it on
config.BACKGROUND_TASKS = False  # tests that want background jobs turn them on
config.OFFLINE_VOICE = "alan"  # Piper: no Kokoro during tests
config.VOICE_DOWNLOADS = False  # and no voice downloads
config.QUICK_COMMANDS = False  # tests that want simple commands done with no model turn it on
config.LOCAL_MODEL = ""  # no Ollama in tests (tests that want it set it)
config.ANSWER_CACHE = False  # and the same for reusing saved answers


import pytest  # noqa: E402
import requests  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Tests must never hit real services; a test that needs a response
    patches requests itself."""
    def blocked(*a, **k):
        raise requests.ConnectionError("network disabled in tests")
    monkeypatch.setattr(requests, "get", blocked)
    monkeypatch.setattr(requests, "post", blocked)
    monkeypatch.setattr(requests.Session, "request", blocked)
    # The internet counts as up unless a test says otherwise (brain/network.py).
    from brain import network
    monkeypatch.setattr(network, "_check", lambda: True)
    monkeypatch.setattr(network, "_state", {"online": None, "until": 0.0})


@pytest.fixture(autouse=True)
def private_memory(monkeypatch, tmp_path):
    """Each test saves history, settings and facts in its own temp memory/ folder."""
    folder = tmp_path / "memory"
    folder.mkdir()
    monkeypatch.setattr(config, "MEMORY_DIR", str(folder))
    from skills import mind_tools
    monkeypatch.setattr(mind_tools, "_mind", None)  # his mind lives in that folder too
    return folder


@pytest.fixture(autouse=True)
def private_whiteboard(monkeypatch, tmp_path):
    """The whiteboard saves its last drawing in memory/; keep tests' drawings out of it."""
    from skills import whiteboard
    monkeypatch.setattr(whiteboard, "_saved_path", lambda: str(tmp_path / "whiteboard.json"))


@pytest.fixture(autouse=True)
def private_files(monkeypatch, tmp_path):
    """File tools only ever see a fake home folder, and keep their undo log there."""
    home = tmp_path / "home"
    for name in ("Desktop", "Documents", "Downloads"):
        (home / name).mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setattr(config, "FILE_FOLDERS", ["Desktop", "Documents", "Downloads"])
    from skills import files
    monkeypatch.setattr(files, "_undo_path", lambda: str(tmp_path / "file_undo.json"))
    monkeypatch.setattr(files, "_plan", None)
    return home


@pytest.fixture(autouse=True)
def no_windows(monkeypatch):
    """Nothing a test does opens a real browser tab, file or Explorer window. (Dec 9: the self-upgrade
    gate runs the suite on his Windows PC, where os.startfile is real, and it opened a pile of tabs.)"""
    import subprocess
    import webbrowser
    from skills import whiteboard
    monkeypatch.setattr(whiteboard, "_app_browser", lambda: None)
    for name in ("open", "open_new", "open_new_tab"):
        monkeypatch.setattr(webbrowser, name, lambda *a, **k: True)
    monkeypatch.setattr(os, "startfile", lambda *a, **k: None, raising=False)
    real_popen = subprocess.Popen

    class _Popen(real_popen):
        """Explorer and browser windows are never started; everything else runs as usual."""
        def __init__(self, args, *a, **k):
            first = args[0] if isinstance(args, (list, tuple)) and args else str(args).split(" ")[0]
            exe = os.path.basename(str(first)).lower()
            if exe.split(".")[0] in ("explorer", "chrome", "msedge", "brave", "firefox", "opera", "start"):
                args = [sys.executable, "-c", "pass"]
            super().__init__(args, *a, **k)
    monkeypatch.setattr(subprocess, "Popen", _Popen)
    monkeypatch.setattr(whiteboard, "_board", {"version": 0, "title": "", "svg": "", "steps": [], "step": 0,
                                               "topic": "", "spec": None, "closed": False})


@pytest.fixture(autouse=True)
def private_caches(monkeypatch, tmp_path):
    """The token count and saved answers live in memory/; keep tests' ones out of it."""
    from brain import cache, usage
    monkeypatch.setattr(usage, "_path", lambda: str(tmp_path / "token_use.json"))
    monkeypatch.setattr(cache, "_path", lambda: str(tmp_path / "answer_cache.json"))
    monkeypatch.setattr(cache, "_data", None)


@pytest.fixture(autouse=True)
def private_file_index(monkeypatch, tmp_path):
    """Answering from his files keeps its index in memory/; tests use their own, keyword search only."""
    from skills import my_files
    monkeypatch.setattr(my_files, "db_path", lambda: str(tmp_path / "rag.sqlite3"))
    monkeypatch.setattr(my_files, "_embedder", ("", None))
    monkeypatch.setattr(my_files, "_last_scan", 0.0)
