"""Test setup: stub out audio and API libraries so tests run anywhere,
without a microphone, speakers, models or network."""
import os
import re
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _key in [k for k in os.environ if k.endswith("_API_KEY") or k == "GITHUB_MODELS_TOKEN"]:
    os.environ.pop(_key)  # his PC has a real GEMINI_API_KEY set: tests picked that brain, failed and then hung
os.environ["ANTHROPIC_API_KEY"] = "test-key"
os.environ["WALL_VIDEO_URL"] = ""  # no YouTube downloads in tests (tests/test_wall_video.py sets its own)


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
config.GPU_STT = False  # never load Whisper onto his real GPU (main._start_extras would)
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
config.SITUATION_CONTEXT = False  # no calendar/weather reads in the prompt (tests that want it turn it on)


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
    from brain import providers
    monkeypatch.setattr(providers, "_score", {})   # how each brain did lately: fresh per test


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


SAFE_EXES = ("python", "python3", "python3.8", "python3.13", "pythonw", "py", "pytest", "git", "node", "gh", "pip",
             "ip", "ping", "where", "which", "whoami", "hostname", "echo", "true", "false", "ls",
             "cat", "uname", "nvidia-smi", "tasklist", "taskkill", "kill", "ffmpeg", "ffprobe")


OPENS = re.compile(r"\bstart\b|start-process|invoke-item|explorer|\bii\b|https?://|\.(?:html?|pdf|pptx?|docx?|xlsx?|png|jpe?g|txt|lnk|url)\b"
                   r"|&&|\|\||;", re.I)


def _may_run(args, shell=False):
    """Is this a command a test may really start? Programs that could put something on his screen may not."""
    words = [str(x) for x in args] if isinstance(args, (list, tuple)) else str(args).split()
    if not words:
        return True
    if shell or not isinstance(args, (list, tuple)):  # a whole command line: anything in it could open a window
        if OPENS.search(" ".join(words)):
            return False
    first = words[0].strip('"')
    if os.path.isabs(first) and os.path.realpath(first).startswith(os.path.realpath(tempfile.gettempdir())):
        return True  # a fake program a test wrote into its own tmp_path (e.g. a stand-in `claude`)
    exe = os.path.basename(first).lower()
    for ext in (".exe", ".cmd", ".bat"):
        exe = exe[:-len(ext)] if exe.endswith(ext) else exe
    if exe in ("cmd", "powershell", "pwsh", "sh", "bash"):  # a shell is fine unless it opens something
        return not OPENS.search(" ".join(words[1:]))
    return exe in SAFE_EXES or exe == os.path.basename(sys.executable).lower().replace(".exe", "")


def _no_input(monkeypatch):
    """No real key presses, mouse moves, window moves, screen locks or shell opens from a test."""
    noop = lambda *a, **k: 1  # noqa: E731
    try:
        import ctypes
        user32, shell32 = ctypes.windll.user32, ctypes.windll.shell32
    except (AttributeError, OSError, ImportError):
        user32 = shell32 = None
    if user32 is not None:
        for name in ("keybd_event", "SendInput", "mouse_event", "SetCursorPos", "LockWorkStation", "ExitWindowsEx",
                     "PostMessageW", "SendMessageW", "ShowWindow", "SetForegroundWindow", "SetWindowPos",
                     "MoveWindow", "BringWindowToTop", "SwitchToThisWindow", "SendMessageTimeoutW"):
            monkeypatch.setattr(user32, name, noop, raising=False)
        for name in ("ShellExecuteW", "ShellExecuteExW", "SHEmptyRecycleBinW"):
            monkeypatch.setattr(shell32, name, noop, raising=False)
    try:
        from skills import whiteboard  # has its own user32 handle
        monkeypatch.setattr(whiteboard, "_user32", lambda: None)
    except Exception:
        pass
    try:
        import pyautogui
    except Exception:
        return
    for name in ("press", "hotkey", "keyDown", "keyUp", "typewrite", "write", "click", "doubleClick", "rightClick",
                 "moveTo", "moveRel", "dragTo", "scroll", "mouseDown", "mouseUp"):
        monkeypatch.setattr(pyautogui, name, lambda *a, **k: None, raising=False)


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
        """Only tools the tests need (Python, git, ...) really start. Any other program (an app, Explorer, a
        browser, `cmd /c start`) runs as a no-op, so a test can't open things on his screen. (Dec 9, ziad:
        "the PC Hikari opens stuff randomly": the self-upgrade gate runs this suite on his PC.)"""
        def __init__(self, args, *a, **k):
            if not _may_run(args, k.get("shell", False)):
                args, k = [sys.executable, "-c", "pass"], {x: v for x, v in k.items() if x != "shell"}
            super().__init__(args, *a, **k)
    monkeypatch.setattr(subprocess, "Popen", _Popen)
    monkeypatch.setattr(os, "system", lambda *a, **k: 0)
    _no_input(monkeypatch)
    monkeypatch.setattr(whiteboard, "_board", {"version": 0, "title": "", "svg": "", "steps": [], "step": 0,
                                               "topic": "", "spec": None, "closed": False})


@pytest.fixture(autouse=True)
def no_real_camera_or_speakers(monkeypatch):
    """Desk mode opened his real webcam and wall mode recorded his real speakers, which crashed the whole run
    on his PC (Dec 27), so the self-upgrade gate could never pass there. CI has neither library."""
    from projector.desk import tracker
    monkeypatch.setattr(tracker.CameraSource, "open", lambda self: False)
    monkeypatch.setitem(sys.modules, "soundcard", None)  # "import soundcard" fails, as if not installed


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


@pytest.fixture(autouse=True)
def no_local_model_server(monkeypatch):
    """Never find the real Ollama / LM Studio on the dev PC; tests that want one fake brain.local_llm._models."""
    from brain import local_llm
    monkeypatch.setattr(local_llm, "_models", lambda base: None)
    local_llm._found.update(at=-1e9, target=None)
