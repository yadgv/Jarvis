"""Hikari's helper: runs on the second Jetson Nano, next to the main room hub.

  - Local brain: a small model in llama.cpp's server (Docker, set up by install_helper.sh) for when
    the internet is down or every free brain fails. A short fixed system prompt keeps it quick on
    the Nano's CPU (the prompt is cached between questions).
  - Speech-to-text: Whisper base.en (faster-whisper), so the main hub hears him without Groq.
  - Standby: if the main hub stops saying hello for 3 minutes, the helper answers his Telegram
    messages (free brains, then the local model) until it's back.

API on TCP 47335 (token from the first hub that pairs, kept in ~/.jarvis-helper/token; delete it to
pair again), found by UDP 47334. See hub/helper_link.py for the hub side. Python 3.8 (the Nano).
Env: HELPER_LLM_URL (default http://127.0.0.1:8080), HELPER_STT_MODEL (base.en)."""
import hmac
import io
import json
import os
import socket
import sys
import threading
import time
import wave
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import free_brains  # noqa: E402
import helper_link  # noqa: E402
import hub_telegram  # noqa: E402

DIR = os.path.expanduser(os.getenv("HELPER_DIR", "~/.jarvis-helper"))
LLM = os.getenv("HELPER_LLM_URL", "http://127.0.0.1:8080").rstrip("/")
STT_MODEL = os.getenv("HELPER_STT_MODEL", "base.en")
STANDBY_AFTER = 180      # seconds without a hello before the helper takes over Telegram
MAX_BODY = 5 * 1024 * 1024
GROQ_STT = "https://api.groq.com/openai/v1/audio/transcriptions"
SYSTEM = ("You are Hikari, a friendly home assistant. The main room hub is busy or offline, so you are the small "
          "backup brain. Answer in one or two short spoken sentences, no lists or markdown. Call him sir. "
          "If you don't know, say so.")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def device_health():
    out = {}
    try:
        temps = []
        for name in os.listdir("/sys/class/thermal"):
            try:
                with open("/sys/class/thermal/{}/temp".format(name)) as f:
                    temps.append(int(f.read().strip()) / 1000.0)
            except (OSError, ValueError):
                pass
        if temps:
            out["temp_c"] = round(max(temps), 1)
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, _, v = line.partition(":")
                info[k] = int(v.split()[0])
        out["mem_pct"] = round(100 - 100.0 * info["MemAvailable"] / info["MemTotal"])
        out["load"] = round(os.getloadavg()[0], 2)
    except (OSError, KeyError, ValueError, ZeroDivisionError, AttributeError):
        pass
    return out


def wav_samples(data):
    """16-bit mono WAV bytes -> float32 samples in -1..1 (numpy)."""
    import numpy as np
    with wave.open(io.BytesIO(data)) as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        if w.getnchannels() > 1:
            pcm = pcm[::w.getnchannels()]
    return pcm.astype(np.float32) / 32768.0


class Node:
    def __init__(self, folder=DIR, llm=LLM):
        self.dir, self.llm = folder, llm
        os.makedirs(folder, exist_ok=True)
        self.token = self._read("token")
        try:
            self.keys = json.loads(self._read("keys.json") or "{}")
        except ValueError:
            self.keys = {}
        self.last_hello, self.pc_up = 0.0, False
        self._llm_ok, self._llm_at, self._model = False, 0.0, None
        self._whisper = None
        self._stt_lock = threading.Lock()
        self.history = []

    def _read(self, name):
        try:
            with open(os.path.join(self.dir, name)) as f:
                return f.read().strip()
        except OSError:
            return ""

    def _write(self, name, text):
        path = os.path.join(self.dir, name)
        with open(path + ".tmp", "w") as f:
            f.write(text)
        os.chmod(path + ".tmp", 0o600)
        os.replace(path + ".tmp", path)

    # --- pairing and hello ---
    def authorized(self, token):
        return bool(self.token) and hmac.compare_digest(str(token or ""), self.token)

    def pair(self, token):
        """The first hub to pair is kept; the same hub may pair again. True if paired."""
        token = str(token or "")
        if len(token) < 16:
            return False
        if self.token and not hmac.compare_digest(token, self.token):
            return False
        self.token = token
        self._write("token", token)
        return True

    def hello(self, body):
        self.last_hello = time.time()
        self.pc_up = bool(body.get("pc_up"))
        keys = {k: v for k, v in (body.get("keys") or {}).items() if k in helper_link.SHARED_KEYS and v}
        if keys and keys != self.keys:
            self.keys = keys
            self._write("keys.json", json.dumps(keys))
        return self.health()

    def main_up(self, now=None):
        return (now or time.time()) - self.last_hello < STANDBY_AFTER

    def health(self):
        h = {"helper": 1, "llm": self.llm_ok(), "stt": self.stt_ok(), "model": self._model,
             "standby": bool(self.token) and not self.main_up()}
        h.update(device_health())
        return h

    # --- local brain ---
    def llm_ok(self):
        if time.time() - self._llm_at > 30:
            self._llm_at = time.time()
            try:
                self._llm_ok = requests.get(self.llm + "/health", timeout=2).ok
                if self._llm_ok and not self._model:
                    data = requests.get(self.llm + "/v1/models", timeout=2).json().get("data") or [{}]
                    self._model = os.path.basename(str(data[0].get("id") or "local"))
            except (requests.RequestException, ValueError):
                self._llm_ok = False
        return self._llm_ok

    def think(self, messages):
        """The local model's reply to a conversation (its last few turns), or ''."""
        now = datetime.now().strftime("%A %d %B %Y, %I:%M %p")
        turns = [{"role": m.get("role"), "content": str(m.get("content") or "")[:600]}
                 for m in messages if m.get("role") in ("user", "assistant")][-4:]
        if not turns:
            return ""
        turns[-1]["content"] = "[{}] {}".format(now, turns[-1]["content"])  # time last: the system prompt stays cached
        body = {"messages": [{"role": "system", "content": SYSTEM}] + turns, "max_tokens": 120,
                "temperature": 0.6, "cache_prompt": True}
        r = requests.post(self.llm + "/v1/chat/completions", json=body, timeout=(3, 85))
        r.raise_for_status()
        return (r.json()["choices"][0]["message"].get("content") or "").strip()

    def complete(self, system, user, max_tokens=400):
        """A one-off answer for the hub's background thinker (mind.py): its own system prompt, longer input."""
        body = {"messages": [{"role": "system", "content": str(system)[:2000]},
                             {"role": "user", "content": str(user)[:6000]}],
                "max_tokens": max(16, min(int(max_tokens or 400), 600)), "temperature": 0.4}
        r = requests.post(self.llm + "/v1/chat/completions", json=body, timeout=(3, 170))
        r.raise_for_status()
        return (r.json()["choices"][0]["message"].get("content") or "").strip()

    # --- speech-to-text ---
    def stt_ok(self):
        try:
            import importlib.util
            return importlib.util.find_spec("faster_whisper") is not None
        except (ImportError, ValueError):
            return False

    def stt(self, data):
        with self._stt_lock:  # one at a time: the Nano has 4 cores
            if self._whisper is None:
                from faster_whisper import WhisperModel
                self._whisper = WhisperModel(STT_MODEL, device="cpu", compute_type="int8", cpu_threads=4)
            segs, _ = self._whisper.transcribe(wav_samples(data), language="en" if STT_MODEL.endswith(".en") else None,
                                               beam_size=1)
            return " ".join(s.text for s in segs).strip()

    # --- standby: answering Telegram while the main hub is down ---
    def answer(self, text):
        if time.time() - getattr(self, "_last_answer", 0) > 300:
            self.history = []
        self._last_answer = time.time()
        msgs = self.history[-6:] + [{"role": "user", "content": text}]
        reply, _ = free_brains.first_reply([{"role": "system", "content": SYSTEM.replace(
            "you are the small backup brain", "you are answering from the backup Nano")}] + msgs, self.keys, log=log)
        if not reply and self.llm_ok():
            try:
                reply = self.think(msgs)
            except (requests.RequestException, ValueError, KeyError) as e:
                log("local brain failed:", e)
        if not reply:
            return "The main room hub is down and I can't reach a brain right now, sir."
        self.history = msgs + [{"role": "assistant", "content": reply}]
        return reply


def make_handler(node):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/health":
                return self._send(200, {"helper": 1, "paired": bool(node.token)})
            self._send(404, {"error": "not found"})

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            if size > MAX_BODY:
                return self._send(413, {"error": "too big"})
            raw = self.rfile.read(size) if size else b""
            try:
                if self.path == "/pair":
                    ok = node.pair(json.loads(raw.decode() or "{}").get("token"))
                    if ok:
                        log("paired with the room hub at", self.client_address[0])
                    return self._send(200 if ok else 403, {"ok": ok})
                if not node.authorized(self.headers.get("X-Hikari-Token")):
                    return self._send(403, {"error": "not paired"})
                if self.path == "/hello":
                    return self._send(200, node.hello(json.loads(raw.decode() or "{}")))
                if self.path == "/think":
                    t = time.time()
                    reply = node.think(json.loads(raw.decode() or "{}").get("messages") or [])
                    log("brain: {:.1f}s".format(time.time() - t))
                    return self._send(200, {"reply": reply})
                if self.path == "/mind":  # the hub's background thinker (mind.py), not a conversation
                    t = time.time()
                    data = json.loads(raw.decode() or "{}")
                    reply = node.complete(data.get("system", ""), data.get("user", ""), data.get("max_tokens", 400))
                    log("mind: {:.1f}s".format(time.time() - t))
                    return self._send(200, {"reply": reply})
                if self.path == "/stt":
                    t = time.time()
                    text = node.stt(raw)
                    log("speech-to-text: {:.1f}s".format(time.time() - t))
                    return self._send(200, {"text": text})
                self._send(404, {"error": "not found"})
            except Exception as e:  # noqa: BLE001  (an error answer, never a dead helper)
                log("{} failed: {}: {}".format(self.path, type(e).__name__, e))
                self._send(500, {"error": type(e).__name__})
    return Handler


def answer_probes(stop=None):
    """Reply to the hub's UDP broadcast so it can find this board."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("", helper_link.DISCOVER_PORT))
    reply = json.dumps({"hikari-helper": 1, "port": helper_link.PORT, "name": socket.gethostname()}).encode()
    while not (stop and stop.is_set()):
        try:
            data, addr = s.recvfrom(512)
            if data.strip() == helper_link.PROBE:
                s.sendto(reply, addr)
        except OSError as e:
            log("discovery:", e)
            time.sleep(5)


def main():
    node = Node()
    server = ThreadingHTTPServer(("0.0.0.0", helper_link.PORT), make_handler(node))
    threading.Thread(target=answer_probes, daemon=True, name="discovery").start()
    threading.Thread(target=hub_telegram.loop, daemon=True, name="standby-telegram",
                     args=(lambda: node.keys, lambda: node.main_up() or not node.token, node.answer, log,
                           GROQ_STT)).start()
    log("helper Nano ready on port", helper_link.PORT, "| paired" if node.token else "| waiting for the room hub")
    server.serve_forever()


if __name__ == "__main__":
    main()
