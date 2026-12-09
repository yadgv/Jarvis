"""The second Nano (hub/helper_node.py, hub/helper_link.py) and the hedged free brains (hub/free_brains.py)."""
import ast
import json
import urllib.error
import urllib.request
import importlib.util
import os
import socket
import sys
import threading
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "hub")]
import free_brains  # noqa: E402
import helper_link  # noqa: E402
import helper_node  # noqa: E402


def _free_port(kind=socket.SOCK_STREAM):
    s = socket.socket(socket.AF_INET, kind)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_helper_files_are_python_38():
    for name in ("free_brains.py", "helper_link.py", "helper_node.py"):
        with open(os.path.join(ROOT, "hub", name)) as f:
            ast.parse(f.read(), feature_version=(3, 8))


def test_hedged_request_takes_the_faster_brain():
    calls = []

    def asker(key, url, model, messages, max_tokens):
        calls.append(model)
        if model == "openai/gpt-oss-120b":
            time.sleep(1.0)  # slow first choice
            return "slow"
        return "fast"
    t = time.time()
    reply, model = free_brains.first_reply([], {"GROQ_API_KEY": "g"}, {}, log=lambda *a: None,
                                           hedge_after=0.05, asker=asker)
    assert reply == "fast" and model == "openai/gpt-oss-20b" and time.time() - t < 0.8


def test_failed_brain_is_rested_and_next_answers():
    rest = {}

    def asker(key, url, model, messages, max_tokens):
        if model == "openai/gpt-oss-120b":
            raise RuntimeError("429 rate limit")
        return "ok " + model
    reply, model = free_brains.first_reply([], {"GROQ_API_KEY": "g", "CEREBRAS_API_KEY": "c"}, rest,
                                           log=lambda *a: None, asker=asker)
    assert reply == "ok openai/gpt-oss-20b" and rest["openai/gpt-oss-120b"] > time.time() + 200
    assert free_brains.first_reply([], {}, {}, asker=asker) == (None, None)


def test_cloudflare_needs_account_id():
    assert not [t for t in free_brains.targets({"CLOUDFLARE_API_TOKEN": "x"}) if "cloudflare" in t[1]]
    t = free_brains.targets({"CLOUDFLARE_API_TOKEN": "x", "CLOUDFLARE_ACCOUNT_ID": "abc"})
    assert t and "/accounts/abc/ai/v1/" in t[0][1]


class _Resp:
    def __init__(self, code, body):
        self.status_code, self.ok, self._body = code, code < 400, body

    def json(self):
        return json.loads(self._body.decode() or "{}")

    def raise_for_status(self):
        if not self.ok:
            raise requests.HTTPError(str(self.status_code))


def _local_post(url, json=None, data=None, headers=None, timeout=None):
    """requests.post for 127.0.0.1 only (the test conftest blocks the network)."""
    import json as _json
    body = _json.dumps(json).encode() if json is not None else (data or b"")
    req = urllib.request.Request(url, data=body, headers=dict(headers or {}, **{"Content-Type": "application/json"}))
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return _Resp(r.status, r.read())
    except urllib.error.HTTPError as e:
        return _Resp(e.code, e.read())
    except OSError as e:
        raise requests.ConnectionError(str(e))


def _start_node(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "post", _local_post)
    port = _free_port()
    monkeypatch.setattr(helper_link, "PORT", port)
    node = helper_node.Node(folder=str(tmp_path / "helper"), llm="http://127.0.0.1:1")
    server = helper_node.ThreadingHTTPServer(("127.0.0.1", port), helper_node.make_handler(node))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return node, server


def test_hub_pairs_with_helper_and_uses_its_brain(tmp_path, monkeypatch):
    node, server = _start_node(tmp_path, monkeypatch)
    monkeypatch.setattr(node, "llm_ok", lambda: True)
    monkeypatch.setattr(node, "stt_ok", lambda: True)
    monkeypatch.setattr(node, "think", lambda messages: "Fine, sir. " + messages[-1]["content"])
    monkeypatch.setattr(node, "stt", lambda data: "heard {} bytes".format(len(data)))
    monkeypatch.setenv("HUB_HELPER", "127.0.0.1")
    keys = {"GROQ_API_KEY": "g", "ANTHROPIC_API_KEY": "paid", "TELEGRAM_BOT_TOKEN": "t"}
    hub = helper_link.Helper(str(tmp_path / "helper.json"), log=lambda *a: None, get_keys=lambda: keys)
    try:
        assert hub.contact() and hub.up() and hub.can("llm")
        assert node.keys == {"GROQ_API_KEY": "g", "TELEGRAM_BOT_TOKEN": "t"}  # never the paid key
        assert hub.think([{"role": "user", "content": "hi"}]) == "Fine, sir. hi"
        assert hub.stt(b"x" * 10) == "heard 10 bytes"
        assert "up" in hub.describe() and hub.summary()["llm"]
        other = helper_link.Helper(str(tmp_path / "other.json"), log=lambda *a: None, get_keys=dict)
        assert not other.contact()  # the helper keeps the first hub
    finally:
        server.shutdown()


def test_dead_helper_is_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(helper_link, "PORT", _free_port())
    monkeypatch.setattr(requests, "post", _local_post)
    monkeypatch.setattr(helper_link, "discover", lambda *a, **k: None)
    monkeypatch.setenv("HUB_HELPER", "127.0.0.1")
    hub = helper_link.Helper(str(tmp_path / "h.json"), log=lambda *a: None)
    assert not hub.contact() and not hub.up()
    assert hub.think([{"role": "user", "content": "x"}]) is None and hub.stt(b"") is None
    assert "isn't answering" in hub.describe()


def test_discovery_finds_the_helper(monkeypatch):
    monkeypatch.setattr(helper_link, "DISCOVER_PORT", _free_port(socket.SOCK_DGRAM))
    stop = threading.Event()
    threading.Thread(target=helper_node.answer_probes, args=(stop,), daemon=True).start()
    time.sleep(0.2)
    try:
        assert helper_link.discover(timeout=1.0, addrs=["127.0.0.1"]) == "127.0.0.1"
    finally:
        stop.set()
        helper_link.discover(timeout=0.2, addrs=["127.0.0.1"])  # wakes the loop so it ends


def test_standby_only_when_main_hub_is_quiet(tmp_path):
    node = helper_node.Node(folder=str(tmp_path), llm="http://127.0.0.1:1")
    node.hello({"keys": {}})
    assert node.main_up()
    assert not node.main_up(now=time.time() + helper_node.STANDBY_AFTER + 1)
    node._llm_at, node._llm_ok = time.time(), True
    node.think = lambda msgs: "Local answer, sir."
    assert node.answer("what's 2+2") == "Local answer, sir."  # no keys: the local model answers


def test_helper_question_is_recognised():
    for t in ("is the helper on", "how's the helper", "is the second nano working"):
        assert helper_link.ASK.search(t), t
    assert not helper_link.ASK.search("help me with homework")


def _nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_hub_offline_asks_the_helper(monkeypatch):
    nano = _nano()
    hub = nano.Hub.__new__(nano.Hub)

    class PC:
        def up(self):
            return False

    class Helper:
        health = {"model": "gemma"}

        def can(self, what):
            return True

        def think(self, messages):
            return "Offline but here, sir."
    hub.pc, hub.helper, hub.brain = PC(), Helper(), nano.FreeBrain({})
    monkeypatch.setattr(nano, "online", lambda: False)
    assert hub._remote("tell me a joke") == "Offline but here, sir."
    hub.helper.can = lambda what: False
    assert hub._remote("tell me a joke") == nano.OFFLINE


def test_pc_cloudflare_needs_account_id(monkeypatch):
    import config
    from brain import providers
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", "x", raising=False)
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", None, raising=False)
    assert not providers.has_key("cloudflare")
    monkeypatch.setattr(config, "CLOUDFLARE_ACCOUNT_ID", "acc", raising=False)
    assert providers.has_key("cloudflare")
    assert "/accounts/acc/" in providers.free_targets("cloudflare")[0]["url"]
