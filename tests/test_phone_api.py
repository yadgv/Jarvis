"""The hub's phone API (hub/phone_api.py): Siri Shortcut / web app talk to Hikari."""
import ast
import importlib.util
import json
import os
import urllib.error
import urllib.request

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _mod():
    spec = importlib.util.spec_from_file_location("phone_api", os.path.join(ROOT, "hub", "phone_api.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_is_python_38():
    for rel in (os.path.join("hub", "phone_api.py"), os.path.join("tests", "test_phone_api.py")):
        with open(os.path.join(ROOT, rel)) as f:
            ast.parse(f.read(), feature_version=(3, 8))


def test_addresses():
    m = _mod()
    assert m.allowed_address("192.168.1.20") and m.allowed_address("100.101.2.3")  # home, Tailscale
    assert m.allowed_address("127.0.0.1")
    assert not m.allowed_address("8.8.8.8") and not m.allowed_address("junk")


def test_token_made_once_and_keys_win(tmp_path):
    m = _mod()
    path = str(tmp_path / "phone_token")
    first = m.load_token({}, path)
    assert first and m.load_token({}, path) == first
    assert m.load_token({"PHONE_TOKEN": "mine"}, path) == "mine"


def _post(port, body, token):
    req = urllib.request.Request("http://127.0.0.1:{}/ask".format(port), data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def test_ask_needs_the_token_and_answers(tmp_path):
    m = _mod()
    heard = []
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: heard.append(t) or "Lights on, sir.",
                  lambda *a: None, port=0)
    port = srv.server_address[1]
    try:
        assert _post(port, {"text": "lights on"}, "tok") == {"reply": "Lights on, sir."}
        assert heard == ["lights on"]
        with pytest.raises(urllib.error.HTTPError) as e:
            _post(port, {"text": "lights on"}, "guess")
        assert e.value.code == 401 and heard == ["lights on"]
        with urllib.request.urlopen("http://127.0.0.1:{}/ping".format(port), timeout=5) as r:
            assert json.loads(r.read()) == {"hikari": True}
    finally:
        srv.shutdown()


def test_web_app_static_routes_and_404(tmp_path):
    m = _mod()
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "ok", lambda *a: None, port=0)
    port = srv.server_address[1]
    base = "http://127.0.0.1:{}".format(port)
    try:
        with urllib.request.urlopen(base + "/", timeout=5) as r:
            assert r.status == 200
            assert "text/html" in r.headers.get("Content-Type", "")
            body = r.read().decode("utf-8")
            assert "<html" in body.lower() and "/ask" in body

        with urllib.request.urlopen(base + "/manifest.json", timeout=5) as r:
            assert r.status == 200
            manifest = json.loads(r.read())
            assert isinstance(manifest, dict) and manifest.get("name") == "Hikari"

        with urllib.request.urlopen(base + "/icon.svg", timeout=5) as r:
            assert r.status == 200
            assert "image/svg+xml" in r.headers.get("Content-Type", "")
            assert b"<svg" in r.read().lower()

        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(base + "/does-not-exist", timeout=5)
        assert e.value.code == 404

        req = urllib.request.Request(base + "/does-not-exist", data=b"{}", method="POST")
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req, timeout=5)
        assert e.value.code == 404
    finally:
        srv.shutdown()


def test_hub_starts_it():
    with open(os.path.join(ROOT, "hub", "nano_hub.py")) as f:
        assert "phone_api.start(" in f.read()


def test_chat_history_and_download(tmp_path):
    """Dec 8 (ziad): the hub keeps chat history; the app shows it and can download it as text."""
    m = _mod()
    import chat_log  # loaded by phone_api from hub/
    path = str(tmp_path / "chat.jsonl")
    chat_log.record(path, "what's the weather", "Sunny, sir.", "voice")
    chat_log.record(path, "lights on", "Done, sir.", "phone")
    assert [e["q"] for e in chat_log.load(path, query="sunny")] == ["what's the weather"]
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "", lambda *a: None, port=0,
                  history=lambda days, q: chat_log.load(path, days, query=q))
    port = srv.server_address[1]
    try:
        def get(q):
            req = urllib.request.Request("http://127.0.0.1:{}/history?{}".format(port, q),
                                         headers={"Authorization": "Bearer tok"})
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.headers, r.read().decode()
        _h, body = get("days=7")
        assert [e["src"] for e in json.loads(body)["turns"]] == ["voice", "phone"]
        h, body = get("days=7&format=txt")
        assert "attachment" in h["Content-Disposition"] and "You (phone): lights on" in body and "Hikari: Sunny" in body
    finally:
        srv.shutdown()


class FakeAgency:
    def __init__(self):
        self.did = []

    def phone_view(self):
        return {"level": 2, "pending": [{"id": "a1", "what": "a reply to Sam", "due_s": 600}], "done": []}

    def phone_action(self, data):
        self.did.append(data)
        return "Okay, I won't send a reply to Sam."


def test_agency_view_and_actions_need_the_token(tmp_path):
    m = _mod()
    ag = FakeAgency()
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "", lambda *a: None, port=0, agency=ag)
    port = srv.server_address[1]
    try:
        req = urllib.request.Request("http://127.0.0.1:{}/agency".format(port), headers={"Authorization": "Bearer tok"})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert json.loads(r.read())["pending"][0]["id"] == "a1"
        req = urllib.request.Request("http://127.0.0.1:{}/agency".format(port), data=b'{"do": "cancel", "id": "a1"}',
                                     headers={"Authorization": "Bearer tok"})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert "won't send" in json.loads(r.read())["reply"]
        assert ag.did == [{"do": "cancel", "id": "a1"}]
        req = urllib.request.Request("http://127.0.0.1:{}/agency".format(port), data=b'{"do": "undo"}',
                                     headers={"Authorization": "Bearer nope"})
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req, timeout=5)
        assert e.value.code == 401 and len(ag.did) == 1
    finally:
        srv.shutdown()


def test_app_has_no_hold_to_talk_and_serves_offline_shell():
    m = _mod()
    with open(os.path.join(ROOT, "hub", "phone_web", "index.html"), encoding="utf-8") as f:
        page = f.read()
    assert "micBtn" not in page and "Hold to talk" not in page and "SpeechRecognition" not in page
    assert 'id="actBtn"' in page and "/sw.js" in page
    assert m._STATIC["/sw.js"][0] == "sw.js" and os.path.exists(os.path.join(m.WEB_DIR, "sw.js"))


def test_camera_photo_and_ask(tmp_path):
    m = _mod()
    asked = []
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "", lambda *a: None, port=0,
                  camera_photo=lambda: b"\xff\xd8jpeg", camera_ask=lambda q: asked.append(q) or "A mug, sir.")
    port = srv.server_address[1]
    base = "http://127.0.0.1:{}".format(port)
    try:
        req = urllib.request.Request(base + "/camera/photo", headers={"Authorization": "Bearer tok"})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert r.read() == b"\xff\xd8jpeg" and r.headers["Content-Type"] == "image/jpeg"
        req = urllib.request.Request(base + "/camera/ask", data=b'{"q": "what is this"}',
                                     headers={"Authorization": "Bearer tok"})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert json.loads(r.read()) == {"reply": "A mug, sir."} and asked == ["what is this"]
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(base + "/camera/photo"), timeout=5)
        assert e.value.code == 401
    finally:
        srv.shutdown()


def test_bottom_tab_bar_on_every_page_and_tidy_top():
    """Dec 15: pages switch from a bottom tab bar; the talk page top is brand + Actions + one More button."""
    m = _mod()
    assert m._STATIC["/tabs.js"][0] == "tabs.js" and os.path.exists(os.path.join(m.WEB_DIR, "tabs.js"))
    with open(os.path.join(m.WEB_DIR, "sw.js"), encoding="utf-8") as f:
        assert "/tabs.js" in f.read()
    for name in ("index.html", "history.html", "stats.html", "camera.html"):
        with open(os.path.join(m.WEB_DIR, name), encoding="utf-8") as f:
            page = f.read()
        assert '<script src="/tabs.js"></script>' in page, name
        assert 'class="switch"><a' not in page and '<nav class="switch"><a' not in page, name  # old top pill gone
    with open(os.path.join(m.WEB_DIR, "index.html"), encoding="utf-8") as f:
        page = f.read()
    top = page[page.index("<header>"):page.index("</header>")]
    assert 'id="moreBtn"' in top and 'id="actBtn"' in top
    assert 'id="sceneBtn"' not in top and 'id="tokenBtn"' not in top  # moved into the More sheet
    assert 'id="moreSheet"' in page and 'id="sceneBtn"' in page and 'id="tokenBtn"' in page


def test_split_hub_camera_nano_passes_requests_on_and_falls_back(tmp_path):
    """HUB_ROLE=camera: the phone talks to the camera Nano, the AI Nano answers; /peer stays local; AI Nano
    down -> the camera Nano answers like the old single hub."""
    ai, cam = _mod(), _mod()
    b = ai.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "b"), lambda t: "from AI", lambda *a: None, port=0)
    a = cam.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "a"), lambda t: "from camera", lambda *a: None, port=0,
                  routes={"PC POST /peer": lambda tok, body: {"local": True}})
    ai.PEERS.add("127.0.0.1")
    to = ["http://127.0.0.1:{}".format(b.server_address[1])]
    cam.PROXY["to"] = lambda: to[0]
    port = a.server_address[1]
    try:
        assert _post(port, {"text": "hi"}, "tok") == {"reply": "from AI"}
        req = urllib.request.Request("http://127.0.0.1:{}/peer".format(port), data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json", "X-Hub-Token": "x"})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert json.loads(r.read()) == {"local": True}
        b.shutdown()
        b.server_close()
        assert _post(port, {"text": "hi"}, "tok") == {"reply": "from camera"}
    finally:
        a.shutdown()
