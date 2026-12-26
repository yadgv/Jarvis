"""The Lock-in app on the hub: the phrases (lockin_words.py) and the hub's small copy (hub/lockin.py)."""
import ast
import importlib.util
import json
import os
import sys
from datetime import datetime

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import lockin_words as words  # noqa: E402

GOALS = [{"id": "g1", "name": "20 min workout", "tiny": "10 push-ups"},
         {"id": "g2", "name": "Quran, 2 pages", "tiny": "1 page"}]
TIMES = {"fajr": "06:23", "dhuhr": "12:19", "asr": "14:29", "maghrib": "16:46", "isha": "18:13"}


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "hub", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ms(day, hhmm):
    return int(datetime.strptime(day + " " + hhmm, "%Y-%m-%d %H:%M").timestamp() * 1000)


def copy(**changes):
    return dict({"day": "2027-01-03", "at": ms("2027-01-03", "15:10"), "paused": False, "logged": ["fajr", "dhuhr"],
                 "goals": [dict(GOALS[0], area="body", done=True), dict(GOALS[1], area="deen", done=False)],
                 "sleep": 390, "got": [],
                 "times": {d: {p: ms(d, t) for p, t in TIMES.items()} for d in ("2027-01-03", "2027-01-04")}}, **changes)


class Clock:
    def __init__(self):
        self.to("2027-01-03", "15:12")

    def to(self, day, hhmm):
        self.t = ms(day, hhmm) / 1000

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def hub(tmp_path, clock):
    h = _load("lockin").LockIn(str(tmp_path), now=clock)
    assert h.sync(copy()) == {"ok": True, "waiting": []}
    return h


def test_python_38():
    for rel in ("lockin_words.py", "hub/lockin.py"):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            ast.parse(f.read(), feature_version=(3, 8))


@pytest.mark.parametrize("said, want", [
    ("Hikari, what's left today?", {"ask": "left"}),
    ("What do I have left to do today", {"ask": "left"}),
    ("How’s my day going?", {"ask": "left"}),
    ("I prayed Asr.", {"prayers": ["asr"]}),
    ("I just prayed Dhuhr and Asr at the mosque", {"prayers": ["dhuhr", "asr"]}),
    ("I just prayed", {"prayers": []}),
    ("I missed Fajr", {"in_app": True}),
    ("I prayed Isha yesterday", {"in_app": True}),
    ("I did my workout", {"goal": "g1", "how": "full"}),
    ("I did ten pushups", {"goal": "g1", "how": "tiny"}),
    ("I did the tiny version of Quran", {"goal": "g2", "how": "tiny"}),
    ("I read Quran today", {"goal": "g2", "how": "full"}),
    ("I slept from 11 to 6", {"sleep": ["23:00", "06:00"]}),
    ("I slept from 12:30 to 7:15 am last night", {"sleep": ["00:30", "07:15"]}),
    ("I slept 7 hours", {"sleep": None}),
    ("when is Asr", None), ("I did my homework", None), ("what's left in the fridge", None),
    ("I prayed for good weather", None), ("I read an article about workout plans for beginners", None),
    ("I slept badly", None), ("", None),
    ("okay what's left today", {"ask": "left"}), ("What do I still have to do today?", {"ask": "left"}),
    ("anything left today", {"ask": "left"}), ("have I prayed Asr yet", {"ask": "left"}),
    ("which prayers do I have left", {"ask": "left"}), ("what do I have to do today", None),
    ("I'm done with my workout", {"goal": "g1", "how": "full"}), ("finished my workout", {"goal": "g1", "how": "full"}),
    ("I'm done with Asr", {"prayers": ["asr"]}), ("I haven't prayed Asr yet", {"in_app": True}),
    ("I missed the bus before Asr", None), ("I missed my call with Isha", None), ("I skipped lunch before Dhuhr", None),
    ("I slept for two hours in class", None), ("I slept 7.5 hours last night", {"sleep": None}),
    ("I read about workouts", None)])
def test_phrases(said, want):
    assert words.read(said, GOALS) == want


EVERYDAY = [{"id": "read", "name": "Read 10 pages", "tiny": "Open the book"},
            {"id": "bed", "name": "No phone in bed", "tiny": "Phone on the desk"},
            {"id": "focus", "name": "One focus block", "tiny": "10 minutes of work"},
            {"id": "walk", "name": "Walk", "tiny": "Stand up"}]


@pytest.mark.parametrize("said", [
    "I read the news", "I read an email", "I read it", "I read the room", "I did my bed", "I did the phone",
    "I did the focus group", "I did walk the dog", "I finished work", "I finished the book"])
def test_ordinary_sentences_are_left_alone(said):
    assert words.read(said, EVERYDAY) is None


@pytest.mark.parametrize("said, goal, how", [
    ("I read 10 pages", "read", "full"), ("I read ten pages today", "read", "full"), ("I did my walk", "walk", "full"),
    ("I did a focus block", "focus", "full"), ("I did no phone in bed", "bed", "full"),
    ("I did 10 minutes of work", "focus", "tiny"), ("I did the tiny version of my walk", "walk", "tiny")])
def test_everyday_goals(said, goal, how):
    assert words.read(said, EVERYDAY) == {"goal": goal, "how": how}


def test_two_goals_fit():
    more = GOALS + [{"id": "g3", "name": "Evening workout", "tiny": "Stretch"}]
    assert words.read("I did my workout", more) == {"goals": ["g1", "g3"]}


def test_whats_left(hub, clock):
    assert hub.answer("what's left today") == \
        "As of 3:10 PM, you have Asr and Quran 2 pages left. Next is Maghrib at 4:46 PM."
    hub.sync(copy(logged=["fajr", "dhuhr", "asr"], goals=[dict(GOALS[0], area="body", done=True)]))
    assert hub.answer("what's left today") == "As of 3:10 PM, nothing is left right now. Next is Maghrib at 4:46 PM."
    hub.sync(copy(paused=True))
    assert hub.answer("what's left today") == "Today is paused, sir."


def test_yesterdays_copy_is_not_today(hub, clock):
    clock.to("2027-01-04", "02:00")  # before Fajr it is still the same day
    assert hub.answer("what's left today").startswith("As of 3:10 PM, you have Asr, Maghrib, Isha and")
    clock.to("2027-01-04", "09:00")
    assert hub.answer("what's left today") == \
        "I haven't heard from the app today. By the times, Fajr has come in. Open the app to update me."
    clock.to("2027-01-09", "09:00")
    assert hub.answer("what's left today") == "I don't have your day yet, sir. Open the Lock-in app."


def test_not_connected_means_not_for_me(tmp_path):
    h = _load("lockin").LockIn(str(tmp_path))
    assert h.answer("what's left today") is None and h.answer("I prayed Asr") is None


def test_logging_by_voice_comes_later(hub):
    for said in ("I prayed Asr", "I did my workout", "I slept from 11 to 6"):
        assert hub.answer(said) == "I can't log by voice yet, sir. Tap it in the app."
    assert hub.answer("I missed Fajr") == "Mark that one in the app, sir."
    assert hub.answer("when is Asr") is None


def test_bad_copies_change_nothing_and_extras_are_not_kept(hub, tmp_path):
    before = (tmp_path / "lockin.json").read_text()
    for bad in ({}, copy(day="today"), copy(at="now"), copy(logged="asr"), copy(goals=[1]), copy(times={"x": {}}),
                copy(times={"2027-01-03": {"fajr": "soon"}})):
        assert "error" in hub.sync(bad)
    assert (tmp_path / "lockin.json").read_text() == before
    hub.sync(copy(notes="private", place={"lat": 1}))
    assert "private" not in (tmp_path / "lockin.json").read_text() and "place" not in json.dumps(hub.for_pc({}))


def test_the_pc_gets_goals_times_and_answers(hub, tmp_path):
    got = hub.for_pc({})
    assert got["goals"] == GOALS and set(got["times"]) == {"2027-01-03", "2027-01-04"}
    assert hub.for_pc({"text": "what's left today"})["reply"].startswith("As of 3:10 PM")
    assert hub.for_pc({"text": "play music"}) == {"reply": None}
    assert _load("lockin").LockIn(str(tmp_path)).for_pc({}) == got  # after a restart


# --- served by the hub ------------------------------------------------------------------------------------
import http.client  # noqa: E402


def _ask(port, method, path, body=None, token="tok"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path, json.dumps(body) if body is not None else None, {"Authorization": "Bearer " + token})
    r = c.getresponse()
    out = r.status, r.getheader("Content-Type"), r.getheader("Location"), r.read()
    c.close()
    return out


@pytest.fixture
def served(hub, tmp_path):
    lines = []
    srv = _load("phone_api").start({"PHONE_TOKEN": "tok"}, str(tmp_path / "t"), hub.answer,
                                   lambda *a: lines.append(" ".join(map(str, a))), port=0,
                                   private=hub.matches, routes={"POST /lockin/sync": hub.sync})
    yield srv.server_address[1], lines
    srv.shutdown()


def test_the_app_is_served_whole(served):
    port, _ = served
    assert _ask(port, "GET", "/lockin")[::2] == (301, "/lockin/")
    with open(os.path.join(ROOT, "hub", "phone_web", "lockin", "sw.js"), encoding="utf-8") as f:
        files = json.loads(f.read().split("const FILES = ", 1)[1].split(";\n", 1)[0])
    assert len(files) > 15
    kinds = {".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".woff2": "font/woff2",
             ".webmanifest": "application/manifest+json"}
    for name in files + ["sw.js"]:
        status, kind, _, body = _ask(port, "GET", "/lockin/" + name.replace("./", ""))
        assert status == 200 and body and kind.startswith(kinds.get(os.path.splitext(name)[1], "text/html")), name
    assert _ask(port, "GET", "/lockin/../phone_api.py")[0] == 404
    assert _ask(port, "GET", "/lockin/nothing.js")[0] == 404


def test_sync_needs_the_token(served, hub):
    port, _ = served
    assert _ask(port, "POST", "/lockin/sync", copy(paused=True), token="guess")[0] == 401
    assert not hub.copy["paused"]
    status, _, _, body = _ask(port, "POST", "/lockin/sync", copy(paused=True))
    assert status == 200 and json.loads(body) == {"ok": True, "waiting": []} and hub.copy["paused"]


def test_the_phone_app_keeps_it_out_of_the_log(served):
    port, lines = served
    body = _ask(port, "POST", "/ask", {"text": "what's left today"})[3]
    assert b"you have Asr" in body
    assert not any("left" in x or "Asr" in x for x in lines) and any("(Lock-in)" in x for x in lines)


@pytest.fixture
def nano(tmp_path, monkeypatch):
    mod = _load("nano_hub")
    for name in ("CHAT_FILE", "STATS_FILE"):
        monkeypatch.setattr(mod, name, str(tmp_path / name))
    mod.lines = []
    monkeypatch.setattr(mod, "log", lambda *a: mod.lines.append(" ".join(map(str, a))))

    def hub_with(lockin, role="all"):
        h = mod.Hub.__new__(mod.Hub)
        h.role, h.lockin, h.names_lock = role, lockin, mod.threading.Lock()

        def never(*a, **k):
            raise AssertionError("something else saw a Lock-in phrase")
        for name in ("_learn", "_deals_cmd", "_camera_cmd", "_projector_cmd", "_peer", "_answer"):
            setattr(h, name, never)
        return h
    mod.hub_with = hub_with
    return mod


def test_no_records_on_the_hub(nano, hub, tmp_path):
    h = nano.hub_with(hub)
    assert "you have Asr" in h.answer("what's left today", "phone")
    h.spoke()  # what the voice calls when it starts: must not write a stats line either
    assert not (tmp_path / "CHAT_FILE").exists() and not (tmp_path / "STATS_FILE").exists()
    assert h.private("what's left today") and not h.private("play some music")


def test_a_private_reply_is_not_logged_or_kept(nano, monkeypatch):
    v = nano.Voice.__new__(nano.Voice)
    kept = []
    v.lock, v.speakers, v.key, v.voice = nano.threading.RLock(), 0, None, "x"
    monkeypatch.setattr(nano.os, "makedirs", lambda *a, **k: kept.append(a))
    v._local = lambda text: v._keep(text, b"sound")
    v._cached = lambda text: None
    v.say("Asr is left", private=True)
    assert not kept and not any("Asr" in x for x in nano.lines)
    v.say("Done, sir.")
    assert kept and any("Done, sir." in x for x in nano.lines)


def test_the_camera_nano_asks_the_other_one(nano, tmp_path):
    names = nano.lockin.Names(str(tmp_path))
    h = nano.hub_with(None, role="camera")
    h.lockin_names = names
    assert not h.private("I prayed Asr")  # the app isn't connected: nothing changes
    names.set(GOALS)
    assert nano.lockin.Names(str(tmp_path)).matches("I did my workout")  # after a restart
    asked = []
    h._peer = lambda body, timeout=0: asked.append(body) or {"reply": "Asr is left."}
    assert h.answer("I did my workout", "phone") == "Asr is left." and asked[0]["ask"] == "I did my workout"
    h._peer = lambda body, timeout=0: None
    assert h.answer("I prayed Asr") == "I can't reach the hub's other half, sir. Tap it in the app."
    assert "error" in h.lockin_sync(copy())
    assert not (tmp_path / "CHAT_FILE").exists() and not (tmp_path / "STATS_FILE").exists()
    names.set(None)
    assert not h.private("I prayed Asr")


def test_the_ai_nano_sends_only_the_names(nano, hub):
    h, sent = nano.hub_with(hub, role="ai"), []
    h._peer = lambda body, timeout=0: sent.append(body) or {"ok": True}
    h._send_names()
    h._send_names()
    assert sent == [{"lockin": GOALS}]
    hub.sync({"forget": True})
    h._send_names()
    assert sent[1:] == [{"lockin": None}]


def test_side_paths_stay_private(nano, hub):
    h, said = nano.hub_with(hub), []
    h.voice = type("V", (), {"say": lambda self, text, private=False: said.append((text, private))})()
    h._kit_action("say:what's left today")
    assert said[0][1] is True
    h.phone = type("P", (), {"on_wifi_lately": lambda self: False})()
    h._gate_told = nano.time.time()
    assert h._gated("what's left today") is None
    assert not any("left" in x for x in nano.lines)


def test_forget_on_disconnect(hub, tmp_path):
    assert hub.sync({"forget": True}) == {"ok": True}
    assert not (tmp_path / "lockin.json").exists() and hub.answer("what's left today") is None


# --- PC Hikari ---------------------------------------------------------------------------------------------
@pytest.fixture
def link(hub, monkeypatch):
    import lockin_link
    asked = []

    def post(body, timeout=0):
        asked.append(body)
        return hub.for_pc(body)
    monkeypatch.setattr(lockin_link, "_post", post)
    lockin_link.refresh()
    del asked[:]
    lockin_link.asked = asked
    return lockin_link


def test_the_pc_passes_only_lockin_phrases_on(link, monkeypatch):
    assert link.answer("play some music") is None and link.asked == []
    assert link.answer("what's left today").startswith("As of 3:10 PM")
    assert link.goal_names() == ["20 min workout", "Quran, 2 pages"] and "2027-01-03" in link.times()
    monkeypatch.setattr(link, "_post", lambda body, timeout=0: None)
    link.refresh()  # the hub is off: what it said before is kept
    assert link.answer("I did my workout") == "I can't reach the hub, sir. Tap it in the app."


def test_not_connected_on_the_pc():
    import lockin_link
    assert lockin_link.answer("what's left today") is None


def test_no_model_history_or_usage_on_the_pc(link, monkeypatch, capsys):
    import telegram_bot
    from brain import llm, usage

    def never(*a, **k):
        raise AssertionError("something else saw a Lock-in phrase")
    monkeypatch.setattr(usage, "begin", never)
    monkeypatch.setattr(llm, "_think_stream", never)
    assert "".join(llm.think_stream("what's left today")).startswith("As of 3:10 PM")
    sent = []
    monkeypatch.setattr(telegram_bot, "send", lambda chat, text: sent.append(text))
    monkeypatch.setattr(telegram_bot, "_allowed", lambda: [7])
    telegram_bot.handle({"message": {"chat": {"id": 7}, "from": {"id": 7}, "text": "what's left today"}})
    out = capsys.readouterr().out
    assert sent and sent[0].startswith("As of 3:10 PM") and "Asr" not in out and "left today" not in out


def test_the_pc_forgets_too(link, hub):
    hub.sync({"forget": True})
    link.refresh()
    assert not link.matches("what's left today") and link.answer("what's left today") is None


def test_what_the_hub_sends_on_is_hidden(link, capsys):
    import room_hub
    assert room_hub.ask("what's left today").startswith("As of 3:10 PM")
    out = capsys.readouterr().out
    assert "Asr" not in out and "left today" not in out
