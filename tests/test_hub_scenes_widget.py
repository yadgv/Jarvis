"""Dec 15 wave 2: his own scenes (hub/scenes.py), the widget summary (hub/widget.py), extra phone routes."""
import ast
import importlib.util
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_python_38():
    for rel in ("scenes.py", "widget.py", "phone_api.py"):
        with open(os.path.join(ROOT, "hub", rel)) as f:
            ast.parse(f.read(), feature_version=(3, 8))


def _scenes(tmp_path):
    sc = _load("scenes")
    did = []
    s = sc.Scenes(str(tmp_path), light=lambda st: did.append(("light", st)), play=lambda q: did.append(("play", q)),
                  stop=lambda: did.append(("stop",)), builtin_run=lambda p: did.append(("builtin", p)) or "Built in.",
                  log=lambda *a: None)
    return sc, s, did


def test_make_run_list_delete_by_voice(tmp_path):
    sc, s, did = _scenes(tmp_path)
    r = s.answer("Hikari, make a scene called gaming with purple lights at 40% and play synthwave")
    assert "Saved the gaming scene" in r and "purple 40%" in r and "synthwave" in r
    assert s.saved["gaming"] == {"colour": "purple", "brightness": 40, "music": "synthwave"}
    assert s.answer("gaming scene") == "Gaming scene, sir."
    assert did == [("light", [("colour", "purple"), ("brightness", 40)]), ("play", "synthwave")]
    did.clear()
    for phrase in ("start gaming", "gaming mode", "scene gaming", "switch to gaming"):
        assert s.answer(phrase) == "Gaming scene, sir."
    assert "gaming" in s.answer("what scenes do I have")
    # survives a restart
    assert sc.Scenes(str(tmp_path)).saved["gaming"]["colour"] == "purple"
    assert s.answer("delete the gaming scene") == "Deleted the gaming scene, sir."
    assert s.answer("gaming scene") is None


def test_lights_off_and_quiet_scene(tmp_path):
    _sc, s, did = _scenes(tmp_path)
    s.answer("create a scene named reading: lights off, no music")
    assert s.saved["reading"] == {"off": True, "stop_music": True}
    s.run("reading")
    assert did == [("light", [("off", None)]), ("stop",)]


def test_not_a_scene_and_builtin_names(tmp_path):
    _sc, s, did = _scenes(tmp_path)
    assert s.answer("turn on the lights") is None
    assert s.answer("play some jazz") is None
    assert "built-in" in s.answer("make a scene called movie with blue lights")
    assert "What should the" in s.answer("make a scene called nothing")
    assert s.run("movie") == "Built in." and did == [("builtin", "movie mode")]


def test_phone_save_run_delete(tmp_path):
    _sc, s, did = _scenes(tmp_path)
    out = s.phone({"save": {"name": "Chill", "colour": "teal", "brightness": 30, "off": False, "music": "lofi",
                            "stop_music": False}})
    assert out["reply"] == "Saved chill." and any(x["name"] == "chill" and not x["builtin"] for x in out["scenes"])
    assert s.phone({"save": {"name": "focus", "colour": "red"}}).get("error")  # built-in name
    assert s.phone({"save": {"name": "empty"}}).get("error")  # no settings
    assert s.phone({"run": "chill"})["reply"] == "Chill scene, sir."
    assert s.phone({"run": "nope"})["reply"].startswith("No scene")
    assert s.phone({"delete": "chill"})["reply"] == "Deleted."


def test_widget_summary():
    w = _load("widget")
    now = datetime(2026, 12, 15, 9, 0)
    events = [{"title": "Math", "start": now + timedelta(hours=2), "all_day": False},
              {"title": "Old", "start": now - timedelta(hours=1), "all_day": False},
              {"title": "Holiday", "start": now + timedelta(hours=1), "all_day": True}]
    live = {"pc_online": True, "temp_c": 51.5, "presence": {"zone": "desk", "for_s": 3900}, "alerts": [],
            "timers": [], "playing": "lofi"}
    out = w.summary(live, events, waiting=2, now=now)
    assert out["next"] == "Math at 11:00 AM" and out["headline"] == "Next: Math at 11:00 AM · 2 waiting"
    assert out["you"] == "at desk" and out["you_for"] == "1h 5m" and out["pc"] and out["hub_temp"] == 51.5
    live["alerts"] = ["Mic is off"]
    assert w.summary(live, [], now=now)["headline"] == "Mic is off"
    assert w.summary({}, None, now=now)["headline"] == "All quiet"


def test_extra_routes_need_token(tmp_path):
    m = _load("phone_api")
    got = []
    srv = m.start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), lambda t: "", lambda *a: None, port=0,
                  routes={"GET /widget": lambda q: {"headline": "All quiet", "q": q},
                          "POST /scenes": lambda d: got.append(d) or {"reply": "ok"}})
    port = srv.server_address[1]

    def call(path, body=None, token="tok"):
        req = urllib.request.Request("http://127.0.0.1:{}{}".format(port, path),
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, None
    try:
        assert call("/widget?x=1") == (200, {"headline": "All quiet", "q": {"x": "1"}})
        assert call("/widget", token="bad")[0] == 401
        assert call("/scenes", {"run": "movie"}) == (200, {"reply": "ok"}) and got == [{"run": "movie"}]
        assert call("/scenes", {"run": "x"}, token="bad")[0] == 401 and len(got) == 1
        with urllib.request.urlopen("http://127.0.0.1:{}/hikari-widget.js".format(port), timeout=5) as r:
            assert b"Scriptable" in r.read()
    finally:
        srv.shutdown()
