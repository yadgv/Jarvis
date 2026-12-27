"""The room hub: the PC side (room_hub.py) and the Nano side (hub/nano_hub.py)."""
import ast
import io
import time
import importlib.util
import json
import os
import re
import threading
import urllib.request
from datetime import datetime

import pytest

import config
import room_hub

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_nano_hub_is_python_38():
    """The Nano runs Ubuntu 18.04: the hub must parse as Python 3.8."""
    with open(os.path.join(ROOT, "hub", "nano_hub.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_first_hub_pairs_and_others_are_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    monkeypatch.setattr(config, "GROQ_API_KEY", "gsk_x", raising=False)
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "sk-ant-paid", raising=False)
    got = room_hub.pair("nano-1", "ziad-desktop")
    assert got["token"] and got["keys"]["GROQ_API_KEY"] == "gsk_x"
    assert "ANTHROPIC_API_KEY" not in got["keys"]  # never the paid key
    assert room_hub.pair("nano-1")["token"] == got["token"]
    assert room_hub.pair("someone-else") == {}
    assert room_hub.token_ok(got["token"]) and not room_hub.token_ok("guess")


def test_only_home_addresses():
    assert room_hub.is_home_address("192.168.1.20") and room_hub.is_home_address("10.0.0.5")
    assert not room_hub.is_home_address("8.8.8.8")


def test_ask_over_http(tmp_path, monkeypatch):
    import http.server
    from brain import llm
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    monkeypatch.setattr(llm, "think_stream", lambda text, note="", exclude_tools=(), **k: iter(["Heard:", text]))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), room_hub._Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:{}".format(server.server_address[1])

    def post(path, body, token=""):
        req = urllib.request.Request(base + path, data=json.dumps(body).encode(),
                                     headers={"X-Hub-Token": token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, None
    try:
        assert post("/ask", {"text": "hi"})[0] == 401
        status, paired = post("/pair", {"id": "nano", "name": "n"})
        assert status == 200
        assert post("/ask", {"text": "lights"}, paired["token"]) == (200, {"reply": "Heard: lights"})
    finally:
        server.shutdown()


def test_fixed_commands_without_a_brain():
    nano = _nano()
    now = datetime(2026, 11, 30, 9, 5)
    assert nano.fixed_command("Hey Jarvis, what time is it?", now=now) == "It's 9:05 AM, sir."
    assert "Monday" in nano.fixed_command("what's the date", now=now)
    assert nano.fixed_command("set a timer for five minutes", now=now) == "Timer set for 5 minutes, sir. It ends at 9:10 AM."
    assert nano.duration("timer for 1 hour and 30 seconds") == 3630
    assert nano.fixed_command("cancel the timer") == "Timer cancelled, sir."
    assert nano.fixed_command("tell me a joke") is None


def test_hub_asks_pc_first_then_free_brains_then_offline(monkeypatch):
    nano = _nano()
    hub = nano.Hub.__new__(nano.Hub)
    hub.voice = type("V", (), {"say": lambda self, t: None})()

    class PC:
        on = True

        def up(self):
            return self.on

        def ask(self, text):
            return "From the PC."

    class Brain:
        def think(self, text):
            return "From the cloud."

        def keys(self):
            return {}
    hub.pc, hub.brain = PC(), Brain()
    monkeypatch.setattr(nano, "online", lambda: True)
    assert hub.answer("open my notes") == "From the PC."
    hub.pc.on = False
    assert hub.answer("tell me a joke") == "From the cloud."
    monkeypatch.setattr(nano, "online", lambda: False)
    assert hub.answer("tell me a joke") == nano.OFFLINE
    assert hub.answer("what time is it").startswith("It's")


def test_free_brain_never_uses_claude():
    nano = _nano()
    assert all("anthropic" not in url for _, url, _ in nano.FREE)


def test_fish_settings_come_from_pc_config():
    key, voice, model = _nano().fish_settings()
    assert key == config.FISH_API_KEY and voice == config.FISH_VOICE_ID and model == config.FISH_MODEL


def test_find_card(tmp_path, monkeypatch):
    nano = _nano()
    cards = (" 0 [tegrahda       ]: tegra-hda - tegra-hda\n"
             " 2 [Speakerphone   ]: USB-Audio - EMEET OfficeCore M0 Plus\n")
    real_open = open
    monkeypatch.setattr("builtins.open", lambda p, *a, **k: __import__("io").StringIO(cards)
                        if p == "/proc/asound/cards" else real_open(p, *a, **k))
    assert nano.find_card() == "Speakerphone"


def test_keys_file_on_the_hub(tmp_path):
    f = tmp_path / "keys.env"
    f.write_text("# my keys\nGROQ_API_KEY=gsk_abc\n")
    assert _nano().env_keys(str(f)) == {"GROQ_API_KEY": "gsk_abc"}


def test_uses_pulseaudio_when_it_holds_the_emeet(monkeypatch):
    nano = _nano()
    out = {"sinks": "0\talsa_output.platform-hda\tmodule\n1\talsa_output.usb-EMEET_M0-00.analog-stereo\tmodule\n",
           "sources": "1\talsa_output.usb-EMEET_M0-00.analog-stereo.monitor\tm\n2\talsa_input.usb-EMEET_M0-00.mono\tm\n"}

    calls = []

    class R:
        def __init__(self, cmd, **k):
            calls.append(cmd[1:])
            self.stdout = out.get(cmd[-1], "").encode()
    monkeypatch.setattr(nano.subprocess, "run", R)
    monkeypatch.delenv("HUB_MIC", raising=False)
    monkeypatch.delenv("HUB_SPEAKER", raising=False)
    assert nano.devices() == ("pulse", "pulse")
    # a muted / 0% speakerphone left by the desktop is turned back on
    assert ["set-sink-mute", "alsa_output.usb-EMEET_M0-00.analog-stereo", "0"] in calls
    assert ["set-source-volume", "alsa_input.usb-EMEET_M0-00.mono", "100%"] in calls
    assert os.environ["PULSE_SINK"] == "alsa_output.usb-EMEET_M0-00.analog-stereo"
    assert os.environ["PULSE_SOURCE"] == "alsa_input.usb-EMEET_M0-00.mono"
    monkeypatch.delenv("PULSE_SINK")
    monkeypatch.delenv("PULSE_SOURCE")


def test_hub_gets_calendar_gmail_and_govee_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    monkeypatch.setattr(config, "CALENDAR_ICS_URLS", ["webcal://a/1", "https://b/2"], raising=False)
    monkeypatch.setattr(config, "GMAIL_ADDRESS", "me@gmail.com", raising=False)
    monkeypatch.setattr(config, "GMAIL_APP_PASSWORD", "abcd efgh", raising=False)
    keys = room_hub.pair("nano-x")["keys"]
    assert keys["CALENDAR_ICS_URLS"] == "webcal://a/1 https://b/2"
    assert keys["GMAIL_ADDRESS"] == "me@gmail.com" and "ANTHROPIC_API_KEY" not in keys


def test_hub_reads_his_calendar_when_asked(monkeypatch):
    pytest.importorskip("recurring_ical_events")
    nano = _nano()
    ics = (b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:1\r\nSUMMARY:Thermo exam\r\n"
           b"DTSTART:20261202T140000\r\nDTEND:20261202T160000\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")

    class R:
        content = ics

        def raise_for_status(self):
            pass
    seen = []
    monkeypatch.setattr(nano.requests, "get", lambda url, **k: seen.append(url) or R())
    keys = {"CALENDAR_ICS_URLS": "webcal://cal/x"}
    note = nano.calendar_note("what's on my calendar this week", keys, now=datetime(2026, 12, 1, 9))
    assert "Thermo exam" in note and seen == ["https://cal/x"]
    assert nano.calendar_note("tell me a joke", keys) == ""


def test_no_email_lookup_without_asking_or_a_password():
    nano = _nano()
    assert nano.email_note("tell me a joke", {"GMAIL_ADDRESS": "a", "GMAIL_APP_PASSWORD": "b"}) == ""
    assert nano.email_note("any new email?", {}) == ""


def test_hub_wakes_on_his_names():
    nano = _nano()
    for said in ("Hikari.", "Hey Hikari!", "Nour?", "hey jarvis", "نور"):
        assert nano.is_name(said), said
    for said in ("You too.", "What's the weather like?", "Hikari what time is it"):
        assert not nano.is_name(said), said


def test_name_spotter_finds_a_word_said_alone():
    import numpy as np
    nano = _nano()
    sp = nano.NameSpotter()
    loud, quiet = np.full(1280, 3000, np.int16), np.zeros(1280, np.int16)
    got = [sp.feed(c, s) for c, s in [(quiet, False)] * 6 + [(loud, True)] * 8 + [(quiet, False)] * 6]
    words = [w for w in got if w is not None]
    assert len(words) == 1 and len(words[0]) >= 8 * 1280
    sp = nano.NameSpotter()  # a long sentence (over 4 s) isn't a name
    got = [sp.feed(c, s) for c, s in [(quiet, False)] * 6 + [(loud, True)] * 75 + [(quiet, False)] * 6]
    assert all(w is None for w in got)


def test_keys_file_saved_on_windows(tmp_path):
    f = tmp_path / "keys.env"
    f.write_bytes(b"\xef\xbb\xbfGROQ_API_KEY=gsk_1\r\nGOVEE_API_KEY=\"g2\"\r\n")
    assert _nano().env_keys(str(f)) == {"GROQ_API_KEY": "gsk_1", "GOVEE_API_KEY": "g2"}


def test_hub_falls_back_to_the_calendar_links_in_config():
    assert _nano().config_calendar_urls() == list(config.CALENDAR_ICS_URLS)


def test_more_ways_his_name_is_heard():
    nano = _nano()
    for said in ("Kari", "Ykorri?", "Ikori?", "nor", "Нор.", "Noor."):
        assert nano.is_name(said), said


def test_prayer_questions_get_prayer_times_not_the_clock(monkeypatch):
    nano = _nano()
    days = {"30-11-2026": {"Fajr": "05:59", "Dhuhr": "11:58", "Asr": "14:16", "Maghrib": "16:40", "Isha": "18:10"},
            "01-12-2026": {"Fajr": "06:00", "Dhuhr": "11:58", "Asr": "14:16", "Maghrib": "16:40", "Isha": "18:10"}}
    monkeypatch.setattr(nano, "prayer_times", lambda day: days[day.strftime("%d-%m-%Y")])
    now = datetime(2026, 11, 30, 20, 49)
    assert nano.fixed_command("What time is Fajr?", now=now) == "Fajr is at 6:00 AM tomorrow, sir."
    assert nano.fixed_command("What time is the next prayer?", now=now) == \
        "The next prayer is Fajr at 6:00 AM tomorrow, sir."
    assert nano.fixed_command("when is asr", now=datetime(2026, 11, 30, 9)) == "Asr is at 2:16 PM, sir."
    assert nano.fixed_command("next prayer", now=datetime(2026, 11, 30, 12)) == \
        "The next prayer is Asr at 2:16 PM, sir."


def test_can_you_turn_my_lights_off():
    import govee
    assert govee.parse("Can you turn my lights off?") == ("off", None)


def test_ignores_noise_and_its_own_voice():
    nano = _nano()
    assert not nano.addressed("Thank you.")
    assert not nano.addressed("you")
    assert not nano.addressed("Light off, sir. Anything else?", "Light off, sir. Anything else I can do?")
    assert nano.addressed("Turn the lights red")


def _talking_hub(nano, monkeypatch, heard, replies):
    hub = nano.Hub.__new__(nano.Hub)
    said = []
    hub.voice = type("V", (), {"say": lambda self, t: said.append(t), "reply": lambda self: None})()
    hub.mic = type("M", (), {"drain": lambda self, s: None, "flush": lambda self: 0.0})()
    hub.pc = type("P", (), {"claimed": lambda self, wait=0.0: False})()
    hub.noise, hub.brain = 300.0, type("B", (), {"keys": lambda self: {"GROQ_API_KEY": "k"}})()
    monkeypatch.setattr(nano, "record", lambda *a, **k: object() if heard else None)
    monkeypatch.setattr(nano, "transcribe", lambda s, k: heard.pop(0))
    replies = iter(replies)
    hub.answer = lambda text: next(replies)
    return hub, said


def test_keeps_talking_after_an_answer(monkeypatch):
    nano = _nano()
    heard = ["what time is it", "and the date", "thanks"]
    hub, said = _talking_hub(nano, monkeypatch, heard, ["It's 9 PM, sir.", "The 2nd, sir."])
    hub.converse()
    assert said == ["It's 9 PM, sir.", "The 2nd, sir.", "Very good, sir."] and heard == []


def test_skips_chatter_to_someone_else(monkeypatch):
    nano = _nano()
    monkeypatch.setattr(nano, "_judge", lambda text, last, keys: "dinner" not in text)
    heard = ["what time is it", "mom what's for dinner tonight", "set a timer for ten minutes"]
    hub, said = _talking_hub(nano, monkeypatch, heard, ["It's 9 PM, sir.", "Timer set, sir."])
    hub.converse()
    assert said == ["It's 9 PM, sir.", "Timer set, sir."]


def test_talking_to_me_rules():
    nano = _nano()
    no = lambda *a: False
    assert nano.talking_to_me("Hikari, lights off", "Done, sir.", ask=no)
    assert nano.talking_to_me("yes please", "Shall I play some music?", ask=no)
    assert nano.talking_to_me("and tomorrow?", "It's sunny, sir.", ask=no)
    assert not nano.talking_to_me("you", "Done, sir.", ask=lambda *a: True)
    assert not nano.talking_to_me("I'll be down in a minute", "Done, sir.", ask=no)
    assert nano.talking_to_me("turn it up", "Done, sir.", ask=lambda *a: None)  # no key: short = for him


def test_name_at_the_start_of_a_sentence():
    nano = _nano()
    assert nano.name_then_request("Hikari, turn the lights off.") == "turn the lights off"
    assert nano.name_then_request("Hikari, Hikari won't move.") == "won't move"
    assert nano.name_then_request("I'm Kari.") == ""
    assert nano.name_then_request("Nur") == ""
    assert nano.name_then_request("there are lumber vessels") is None
    assert nano.name_then_request("Corey right") is None


def test_lights_to_max_and_min():
    import govee
    for said in ("Turn my lights to max", "set the lights to maximum", "lights to full brightness",
                 "turn my lights all the way up"):
        assert govee.parse(said) == ("brightness", 100), said
    assert govee.parse("turn the lights to minimum") == ("brightness", 1)


def _music(monkeypatch, tmp_path):
    import importlib
    import subprocess
    import sys
    sys.path.insert(0, os.path.join(ROOT, "hub"))
    m = importlib.import_module("room_music")
    calls = []
    monkeypatch.setattr(m, "SOCK", str(tmp_path / "mpv.sock"))
    monkeypatch.setattr(m.subprocess, "run", lambda args, **k: calls.append(args)
                        or subprocess.CompletedProcess(args, 0, "", ""))
    monkeypatch.setattr(m, "_proc", None)
    return m, calls


def test_room_music_is_python_38():
    with open(os.path.join(ROOT, "hub", "room_music.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_shut_off_music_closes_chromium(monkeypatch, tmp_path):
    m, calls = _music(monkeypatch, tmp_path)
    for said in ("shut off music", "Hikari, stop the music.", "turn off the music please"):
        calls.clear()
        assert m.handle(said)
        assert ["pkill", "-f", "chromium"] in calls


def test_music_commands(monkeypatch, tmp_path):
    m, calls = _music(monkeypatch, tmp_path)
    played = []
    monkeypatch.setattr(m, "play", lambda q: played.append(q) or "Playing")
    monkeypatch.setattr(m, "play_playlist", lambda q, shuffle=False: played.append(("list", q, shuffle)) or "Playing")
    assert m.handle("play Bohemian Rhapsody by Queen") == "Playing"
    assert m.handle("can you play some music") == "Playing"
    assert played == ["bohemian rhapsody by queen", ("list", "top hits", False)]
    # Not music: left for the rest of Hikari.
    for said in ("turn off the lights", "what time is it", "stop", "turn it up", "what is the weather"):
        assert m.handle(said) is None
    monkeypatch.setattr(m, "playing", lambda: True)
    monkeypatch.setattr(m, "_title", "Song A")
    assert m.handle("pause the music") == "Paused, sir."
    assert m.handle("louder").startswith("Volume")
    assert m.handle("what song is this") == "This is Song A, sir."
    assert m.handle("what is the weather") is None
    assert m.handle("stop") and ["pkill", "-f", "chromium"] in calls


def test_hub_routines(monkeypatch):
    nano = _nano()
    lights, songs = [], []
    monkeypatch.setattr(nano.govee, "control", lambda a, v=None, k=None: lights.append((a, v)))
    monkeypatch.setattr(nano.music, "play", lambda q: songs.append(q))
    monkeypatch.setattr(nano.music, "stop_music", lambda: None)
    monkeypatch.setattr(nano, "online", lambda: False)
    hub = nano.Hub.__new__(nano.Hub)
    hub.pc = type("P", (), {"up": lambda self: False})()
    hub.brain = type("B", (), {"keys": lambda self: {}})()
    assert hub.answer("set the mood") == "Setting the mood, sir."
    assert ("colour", "red") in lights and ("brightness", 15) in lights and songs
    lights.clear()
    assert hub.answer("I'm going to sleep now").startswith("Good night")
    assert lights == [("off", None)] and songs[-1] == nano.SLEEP_VIDEO
    assert hub.answer("Good morning") == "Good morning, sir."
    for said, name in (("focus mode", "focus"), ("I'm home", "home"), ("what time is it", None),
                       ("turn off the lights", None)):
        assert nano.which_macro(said) == name
    assert nano.request_then_name("Good morning, Hikari.") == "good morning"
    assert nano.request_then_name("hey Hikari") is None


def test_pc_status_is_cached(monkeypatch):
    """A request never waits for the PC check: the answer comes from the last check."""
    nano = _nano()
    pc = nano.PC.__new__(nano.PC)
    calls = []
    monkeypatch.setattr(pc, "_up", lambda: calls.append(1) or False)
    assert pc.up() is False and pc.up() is False and pc.up() is False
    assert len(calls) == 1


def test_hub_answers_telegram_only_from_allowed_ids(monkeypatch):
    import importlib
    import sys
    sys.path.insert(0, os.path.join(ROOT, "hub"))
    tg = importlib.import_module("hub_telegram")
    sent = []
    monkeypatch.setattr(tg, "call", lambda token, method, http_timeout=15, **p: sent.append((method, p)))
    keys = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_ALLOWED_IDS": "42, 7"}
    msg = {"message": {"chat": {"id": 42}, "from": {"id": 42}, "text": "set the mood"}}
    assert tg.handle(msg, keys, lambda t: "Setting the mood, sir.", lambda *a: None) == "Setting the mood, sir."
    assert ("sendMessage", {"chat_id": 42, "text": "Setting the mood, sir."}) in sent
    stranger = {"message": {"chat": {"id": 9}, "from": {"id": 9}, "text": "lights off"}}
    assert tg.handle(stranger, keys, lambda t: "x", lambda *a: None) is None


def test_hub_gets_the_telegram_bot_when_pairing():
    assert "TELEGRAM_BOT_TOKEN" in room_hub.FREE_KEYS and "TELEGRAM_ALLOWED_IDS" in room_hub.FREE_KEYS
    assert "ANTHROPIC_API_KEY" not in room_hub.FREE_KEYS


def test_several_commands_at_once(monkeypatch):
    nano = _nano()
    done = []
    monkeypatch.setattr(nano.govee, "control", lambda a, v=None, k=None: done.append((a, v)) or "ok")
    monkeypatch.setattr(nano, "online", lambda: True)
    hub = nano.Hub.__new__(nano.Hub)
    hub.voice = type("V", (), {"say": lambda self, t: None})()
    hub.pc = type("P", (), {"up": lambda self: False})()
    asked = []
    hub.brain = type("B", (), {"keys": lambda self: {}, "think": lambda self, t: asked.append(t) or "Joke."})()
    hub.answer("turn the lights on and set to 50%")
    assert done == [("on", None), ("brightness", 50)] and not asked
    done.clear()
    assert hub.answer("turn off the lights and tell me a joke") == "ok Joke."
    assert asked == ["tell me a joke"]
    asked.clear()
    hub.answer("what's the difference between salt and pepper")
    assert asked == ["what's the difference between salt and pepper"]  # nothing local: asked as said


def test_misheard_names():
    nano = _nano()
    for heard in ("Hokari", "Hikaree.", "He kari", "Akari", "Hi Carly"):
        assert nano.is_name(heard), heard
    for heard in ("Harry", "Sorry", "okay", "car", "turn off the lights"):
        assert not nano.is_name(heard), heard
    assert nano.name_then_request("Hey Hokari, turn the lights off") == "turn the lights off"


def test_oled_picture_bytes():
    pytest.importorskip("PIL")
    import importlib
    import sys
    sys.path.insert(0, os.path.join(ROOT, "hub"))
    oled = importlib.import_module("oled")
    from PIL import Image
    img = Image.new("1", (128, 64))
    img.putpixel((0, 0), 1)
    img.putpixel((5, 9), 1)
    rows = oled.pages(img)
    assert rows.shape == (8, 128) and rows[0][0] == 1 and rows[1][5] == 2


def test_mic_restarts_the_hub_when_it_stays_dead(monkeypatch):
    """At boot the card may not be ready: after a few failures the hub exits so systemd starts it fresh."""
    nano = _nano()
    dead = type("P", (), {"stdout": type("S", (), {"read": lambda self, n: b""})(), "kill": lambda self: None})
    monkeypatch.setattr(nano.subprocess, "Popen", lambda *a, **k: dead())
    mic = nano.Mic("plughw:CARD=Gone")
    monkeypatch.setattr(nano.time, "sleep", lambda s: None)
    exits = []
    monkeypatch.setattr(nano.os, "_exit", lambda code: exits.append(code))
    for _ in range(3):
        mic.read()
    assert exits == [3]


def test_hub_plays_whole_playlists(monkeypatch, tmp_path):
    m, calls = _music(monkeypatch, tmp_path)
    started = []
    monkeypatch.setattr(m.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(m, "ytdlp", lambda: "/usr/bin/yt-dlp")
    monkeypatch.setattr(m, "SAVED", str(tmp_path / "playlists.json"))
    (tmp_path / "playlists.json").write_text('{"Gym": "https://www.youtube.com/playlist?list=PLgym"}')
    ids = ["aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc"]
    monkeypatch.setattr(m, "_flat", lambda url, limit: [{"id": i} for i in ids] if "PLgym" in url else [])
    monkeypatch.setattr(m, "find", lambda q: (q, "Song " + q[-1]))
    monkeypatch.setattr(m, "_start", lambda url, title: started.append(title) or setattr(m, "_title", title))
    monkeypatch.setattr(m.threading, "Thread", lambda **k: type("T", (), {"start": lambda self: None})())
    assert m.handle("Hikari, play my gym playlist") == "Playing the gym playlist, sir. 3 songs, starting with Song a."
    monkeypatch.setattr(m, "playing", lambda: True)
    assert m.handle("skip this song") == "Here's Song b, sir."
    assert m.handle("next") == "Here's Song c, sir."
    assert m.handle("previous song") == "Here's Song b, sir."
    assert "gym playlist" in m.handle("what's playing")
    m.handle("next")
    assert m.handle("skip") == "That was the end of the playlist, sir."
    assert m.handle("skip") is None or "no playlist" in m.handle("skip").lower()
    assert m.handle("shuffle my gym playlist").startswith("Shuffling the gym playlist")
    m.stop_music()
    assert m._queue == []


def test_hub_knows_his_youtube_playlists(monkeypatch, tmp_path):
    m, calls = _music(monkeypatch, tmp_path)
    monkeypatch.setattr(m, "SAVED", str(tmp_path / "none.json"))
    assert m.find_playlist("my nightcore playlist")[0].endswith("PL2AZyrVShtHad6u8iW59F5CVLt2KggJdd")
    assert m.find_playlist("nasheeds")[0].endswith("PL2AZyrVShtHbMlsDixEDaumejWgYePhmM")


def test_short_command_before_his_name_is_caught():
    """ "Good morning, Hikari" (about 1.5-3 s) is heard as one phrase, then run as the request."""
    nano = _nano()
    import numpy as np
    spot = nano.NameSpotter()
    chunk = np.zeros(nano.CHUNK, dtype=np.int16)
    got = None
    for speaking in [False] * 6 + [True] * 35 + [False] * 6:  # 2.8 s of speech between pauses
        got = spot.feed(chunk, speaking) if got is None else got
    assert got is not None
    assert nano.request_then_name("Good morning, Hikari.") == "good morning"
    assert nano.WAKE_REPLIES == ("Sir?", "Yes, sir?")


def test_hub_still_talks_when_fish_audio_fails(monkeypatch):
    """Fish out of credits (402): he speaks with the local voice and stops asking Fish for a while."""
    nano = _nano()

    class R:
        ok, status_code, text = False, 402, "Insufficient balance"
        headers = {"content-type": "application/json"}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    posts, ran = [], []
    monkeypatch.setattr(nano.requests, "post", lambda *a, **k: posts.append(1) or R())
    monkeypatch.setattr(nano.subprocess, "run", lambda args, **k: ran.append(args[0])
                        or type("C", (), {"stdout": b"wav"})())
    v = nano.Voice.__new__(nano.Voice)
    v.device, v.key, v.voice, v.model, v.fish_failed_at = "pulse", "k", "v", "s1", 0
    v.say("Sir?")
    v.say("Done, sir.")
    assert posts == [1]                      # Fish asked once, then left alone
    assert ran == ["espeak-ng", "aplay", "espeak-ng", "aplay"]


def test_waits_for_his_answer_after_a_suggestion(monkeypatch):
    nano = _nano()
    monkeypatch.setattr(nano, "_judge", lambda *a: False)  # would ignore him without the rule
    heard = ["set an alarm for 9", "set it for 7", "thanks"]
    hub, said = _talking_hub(nano, monkeypatch, heard,
                             ["You have a lecture at 8, sir; I'd suggest 7 instead.", "Alarm set for 7, sir."])
    hub.converse()
    assert said[1] == "Alarm set for 7, sir."
    assert nano.invites_answer("Shall I dim them instead") and not nano.invites_answer("Done, sir.")
    assert not nano.addressed("you have a lecture at 8 sir", "You have a lecture at 8, sir; I'd suggest 7.")


def test_hub_adds_icloud_event(monkeypatch):
    nano = _nano()
    monkeypatch.setattr(nano, "_icloud", lambda keys: (None, None, [("https://c/rem/", "Reminders"),
                                                                    ("https://c/home/", "Home"),
                                                                    ("https://c/school/", "School")]))
    put = {}

    class R:
        def raise_for_status(self):
            pass
    monkeypatch.setattr(nano.requests, "put", lambda url, data, **k: put.update(url=url, ics=data.decode()) or R())
    keys = {"ICLOUD_USERNAME": "z@icloud.com", "ICLOUD_APP_PASSWORD": "x", "ICLOUD_CALENDAR": "school"}
    assert nano.icloud_add(keys, datetime(2026, 12, 4, 17, 30), 90, "Study: Calc, quiz") == "School"
    assert put["url"].startswith("https://c/school/") and "DTEND:20261204T190000" in put["ics"]
    assert "SUMMARY:Study: Calc\\, quiz" in put["ics"]
    with pytest.raises(LookupError):
        nano.icloud_add({}, datetime(2026, 12, 4), 60, "x")


def test_daddys_home_needs_no_name():
    nano = _nano()
    for said in ("Wake up, daddy's home!", "wake up daddys home", "Dad's home.", "daddy is home", "I'm home"):
        assert nano.which_macro(said) == "home", said
        assert re.search(nano.DADDY_HOME, nano._clean(said)) or "i'm" in said.lower(), said
    assert nano.which_macro("my dad is at work") is None


def test_pc_keys_win_over_old_keys_file(tmp_path, monkeypatch):
    nano = _nano()
    f = tmp_path / "keys.env"
    f.write_text("GMAIL_APP_PASSWORD=old\nHUB_OLED_SH1106=1\n")
    monkeypatch.setattr(nano, "KEYS_FILE", str(f))
    b = nano.FreeBrain.__new__(nano.FreeBrain)
    b.state = {"keys": {"GMAIL_APP_PASSWORD": "newpassword", "GROQ_API_KEY": ""}}
    keys = b.keys()
    assert keys["GMAIL_APP_PASSWORD"] == "newpassword" and keys["HUB_OLED_SH1106"] == "1"


def test_hub_retries_fish_and_keeps_short_replies(tmp_path, monkeypatch):
    """A Fish blip gets one retry; a short reply said once in his voice is replayed from disk, never robotic."""
    nano = _nano()
    monkeypatch.setattr(nano, "PHRASE_DIR", str(tmp_path))
    monkeypatch.setattr(nano, "piper_pcm", lambda text: None)
    monkeypatch.setattr(nano, "online", lambda: True)  # a blip, not a lost connection
    calls = []

    class R:
        ok, status_code, text = True, 200, ""
        headers = {"content-type": "audio/pcm"}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def iter_content(self, n):
            return [b"\x01\x00" * 100]

    def post(*a, **k):
        calls.append(1)
        if len(calls) == 1:
            raise nano.requests.ConnectionError("blip")
        return R()
    monkeypatch.setattr(nano.requests, "post", post)
    played = []
    monkeypatch.setattr(nano.subprocess, "run", lambda args, **k: played.append(args[0])
                        or type("C", (), {"stdout": b"wav"})())
    v = nano.Voice.__new__(nano.Voice)
    v.device, v.key, v.voice, v.model, v.fish_failed_at = "pulse", "k", "v", "s1", 0
    v.say("Done, sir.")
    assert calls == [1, 1] and "espeak-ng" not in played   # retried, Hikari voice
    v.fish_failed_at = 10 ** 12                              # Fish down now
    v.say("done,  sir.")
    assert calls == [1, 1] and "espeak-ng" not in played   # from the phrase cache
    v.say("Something new, sir.")
    assert played[-2:] == ["espeak-ng", "aplay"]           # no Piper here: espeak-ng last resort


def test_voice_busy_while_talking_from_another_thread(monkeypatch):
    """Welcome back / debrief play on the desk thread: one at a time, and the wake loop knows it's talking."""
    import threading as th
    nano = _nano()
    v = nano.Voice.__new__(nano.Voice)
    inside, release, seen = th.Event(), th.Event(), []
    monkeypatch.setattr(v, "_say", lambda text: (seen.append(text), inside.set(), release.wait(2)))
    t = th.Thread(target=v.say, args=("Welcome back, sir.",))
    t.start()
    inside.wait(2)
    assert v.busy()
    release.set()
    t.join(2)
    assert v.busy()                                   # the tail from the speaker
    assert not v.busy(now=nano.time.time() + 2)
    assert seen == ["Welcome back, sir."]


def test_hub_stays_quiet_when_pc_claims_the_wake(monkeypatch):
    nano = _nano()
    pc = nano.PC({"token": "t"})
    assert not pc.claimed()
    assert pc.heard_from("t", "", woke=True)
    assert pc.claimed()
    assert not pc.claimed(now=time.time() + pc.CLAIM_WINDOW + 1)
    assert not nano.PC({"token": "t"}).heard_from("bad", "", woke=True)


def test_pc_alive_passes_the_wake_claim(tmp_path):
    import phone_api
    got = []
    srv = phone_api.start({"PHONE_TOKEN": "p"}, str(tmp_path / "tok"), lambda t: "", lambda *a: None, port=0,
                          pc_alive=lambda tok, ip, woke=False: got.append(woke) or True)
    try:
        url = "http://127.0.0.1:{}/pc-alive".format(srv.server_address[1])
        for body in (b"{}", b'{"woke": true}'):
            req = urllib.request.Request(url, data=body, headers={"X-Hub-Token": "t"})
            assert urllib.request.urlopen(req, timeout=3).status == 200
    finally:
        srv.shutdown()
    assert got == [False, True]


def test_mic_drops_stale_audio_instead_of_lagging(monkeypatch):
    nano = _nano()
    chunk = b"\x01\x00" * nano.CHUNK
    n = int(nano.Mic.MAX_LAG * nano.RATE / nano.CHUNK)

    class Proc:
        def __init__(self):
            self.stdout = io.BytesIO(chunk * (n * 3))
        def kill(self):
            pass

    monkeypatch.setattr(nano.subprocess, "Popen", lambda *a, **k: Proc())
    mic = nano.Mic("x")
    deadline = time.time() + 3
    while mic.lag() < nano.Mic.MAX_LAG and time.time() < deadline:
        time.sleep(0.01)
    assert mic.lag() <= nano.Mic.MAX_LAG + 0.2  # capped: never minutes behind
    assert mic.read().any()
    assert mic.flush() > 0 and mic.lag() <= 0.1  # only the end-of-stream marker can stay


def test_conversation_ends_when_pc_takes_over(monkeypatch):
    nano = _nano()
    heard = ["what time is it", "and the date"]
    hub, said = _talking_hub(nano, monkeypatch, heard, ["It's 9 PM, sir.", "The 2nd, sir."])
    hub.pc = type("P", (), {"claimed": lambda self, wait=0.0: True})()
    hub.converse()
    assert said == ["It's 9 PM, sir."]


def test_claim_wait_only_when_he_may_be_at_the_desk():
    """Dec 7: the 1.2 s wait for PC Hikari's claim ran on every hub wake, even from bed."""
    nano = _nano()
    hub = nano.Hub.__new__(nano.Hub)
    for zone, wait in ((None, nano.PC.CLAIM_WAIT), ("desk", nano.PC.CLAIM_WAIT), ("room", 0.0), ("away", 0.0)):
        hub.desk = type("D", (), {"zone": lambda self, z=zone: z})()
        assert hub.claim_wait() == wait
    hub.desk = None
    assert hub.claim_wait() == nano.PC.CLAIM_WAIT


def test_groq_whisper_429_rests_and_uses_the_local_model(monkeypatch):
    nano = _nano()
    calls = []

    class R:
        ok, status_code, text, headers = False, 429, "rate limit", {"retry-after": "30"}

    monkeypatch.setattr(nano.requests, "post", lambda *a, **k: calls.append(1) or R())
    monkeypatch.setattr(nano, "_local_stt_ok", lambda: True)
    monkeypatch.setattr(nano, "_stt_rest", [0.0])
    monkeypatch.setattr(nano, "_turbo_rest", [time.time() + 999])  # turbo's quota used up too
    import numpy as np
    nano.transcribe(np.zeros(1600), {"GROQ_API_KEY": "k"})
    assert calls == [1] and nano._stt_rest[0] > time.time() + 20
    nano.transcribe(np.zeros(1600), {"GROQ_API_KEY": "k"})
    assert calls == [1]   # resting: straight to the local model


def test_groq_limit_with_no_fallback_says_so_instead_of_mic_muted(monkeypatch):
    """Dec 10: Groq Whisper's free limit + no helper/local Whisper = he couldn't be heard, and the
    empty turns read as 'my microphone may be muted'. Now: spots skip Groq while resting, and a
    real request marks speech-to-text down so the hub says the real reason (once)."""
    nano = _nano()
    calls = []

    class R:
        ok, status_code, text, headers = False, 429, "rate limit", {"retry-after": "30"}

    monkeypatch.setattr(nano.requests, "post", lambda *a, **k: calls.append(1) or R())
    monkeypatch.setattr(nano, "_local_stt_ok", lambda: False)
    monkeypatch.setattr(nano, "_HELPER", [None])
    monkeypatch.setattr(nano, "_stt_rest", [0.0])
    monkeypatch.setattr(nano, "_turbo_rest", [time.time() + 999])
    monkeypatch.setattr(nano, "_stt_strikes", [0])
    import numpy as np
    assert nano.transcribe(np.zeros(1600), {"GROQ_API_KEY": "k"}) == ""
    assert nano._stt_down[0] and nano.stt_limited()
    nano.transcribe(np.zeros(1600), {"GROQ_API_KEY": "k"}, spot=True)
    assert calls == [1]   # a maybe-his-name phrase doesn't spend a call while resting
    hub = nano.Hub.__new__(nano.Hub)
    said = []
    hub.voice = type("V", (), {"say": lambda self, t: said.append(t)})()
    hub.stt_problem()
    hub.stt_problem()
    assert len(said) == 1 and "limit" in said[0]


def test_spot_budget_hourly_cap():
    """Dec 21: TV talk used up the hour's 60 and he couldn't hear his name; now only the cloud share runs out."""
    nano = _nano()
    b = nano.SpotBudget()
    got = [(b.ok(now=i * 20.0), b.cloud(now=i * 20.0)) for i in range(180)]   # one every 20 s for an hour
    assert all(ok for ok, _ in got)
    assert sum(cloud for _, cloud in got) == b.HOURLY


def test_spot_past_the_cloud_share_is_heard_locally(monkeypatch):
    nano = _nano()
    monkeypatch.setattr(nano, "_local_stt_ok", lambda: True)

    def no_cloud(*a, **k):
        raise AssertionError("cloud used")
    monkeypatch.setattr(nano.requests, "post", no_cloud)
    seg = type("S", (), {"text": " Hikari."})()
    local = type("W", (), {"transcribe": lambda self, *a, **k: ([seg], None)})()
    monkeypatch.setitem(nano._local_whisper, "tiny.en", local)
    keys = {"GROQ_API_KEY": "k", "CLOUDFLARE_API_TOKEN": "t", "CLOUDFLARE_ACCOUNT_ID": "a"}
    assert nano.transcribe(nano.np.zeros(1600, dtype="int16"), keys, spot=True, cloud=False) == "Hikari."


def test_hub_update_syncs_keys_from_pc_at_once(monkeypatch, capsys):
    """After an update/restart the hub pulls the PC's free keys right away, not 6 h later;
    paid keys are dropped, values are never logged, and a PC that's off keeps the old keys."""
    nano = _nano()
    monkeypatch.setattr(nano, "save_state", lambda s: None)
    state = {"token": "t", "keys": {"GROQ_API_KEY": "old"}, "keys_at": time.time()}  # synced 1 min before the update

    class R:
        ok = True

        def json(self):
            return {"keys": {"GROQ_API_KEY": "gsk_new", "NVIDIA_API_KEY": "nv_secret", "ANTHROPIC_API_KEY": "sk-ant"}}

    calls = []
    monkeypatch.setattr(nano.requests, "post", lambda *a, **k: calls.append(1) or R())
    pc = nano.PC(state)
    pc.addr = "1.2.3.4"
    pc.refresh_keys()
    assert state["keys"] == {"GROQ_API_KEY": "gsk_new", "NVIDIA_API_KEY": "nv_secret"}
    out = capsys.readouterr().out
    assert "NVIDIA_API_KEY" in out and "nv_secret" not in out and "gsk_new" not in out
    pc.refresh_keys()  # synced this run: waits 6 h again
    assert len(calls) == 1

    def off(*a, **k):
        raise nano.requests.ConnectionError("off")
    pc2 = nano.PC(state)
    pc2.addr = "1.2.3.4"
    monkeypatch.setattr(nano.requests, "post", off)
    pc2.refresh_keys()
    assert state["keys"]["GROQ_API_KEY"] == "gsk_new" and not pc2.keys_synced


def test_pc_sends_every_free_key_in_env_example_but_never_paid():
    """Each provider key in .env.example reaches the hub, except the paid Claude one."""
    with open(os.path.join(ROOT, ".env.example"), encoding="utf-8") as f:
        names = set(re.findall(r"^#?\s*([A-Z_]+(?:_API_KEY|_TOKEN))=", f.read(), re.M))
    paid = {"ANTHROPIC_API_KEY", "FISH_API_KEY"}  # Fish: the hub takes it from config.py
    assert names - paid <= set(room_hub.FREE_KEYS)
    assert not paid & set(room_hub.FREE_KEYS)


def test_groq_turbo_hears_when_large_v3_is_rate_limited(monkeypatch):
    """Dec 21: the PC and both Nanos share one Groq key, so large-v3 said 429 for hours. Turbo has its own
    free quota: a real request tries it before Groq counts as rate-limited."""
    nano = _nano()
    models = []

    class R:
        def __init__(self, model):
            self.ok = model.endswith("turbo")
            self.status_code, self.text, self.headers = (200 if self.ok else 429), "x", {"retry-after": "30"}

        def json(self):
            return {"text": "lights off"}

    def post(url, **k):
        models.append(k["data"]["model"])
        return R(k["data"]["model"])
    monkeypatch.setattr(nano.requests, "post", post)
    monkeypatch.setattr(nano, "_stt_rest", [0.0])
    import numpy as np
    assert nano.transcribe(np.zeros(1600), {"GROQ_API_KEY": "k"}) == "lights off"
    assert models == ["whisper-large-v3", "whisper-large-v3-turbo"] and nano.stt_limited()
    assert nano.transcribe(np.zeros(1600), {"GROQ_API_KEY": "k"}) == "lights off"
    assert models[2:] == ["whisper-large-v3-turbo"]  # large-v3 resting: straight to turbo


def test_split_hub_links_without_the_helper_pairing(monkeypatch, tmp_path):
    """Dec 21: the helper service never ran on the AI Nano, so the camera Nano never knew where it was and the
    /peer token was empty: the two Nanos never talked. Now the camera Nano finds it on the cable and both use
    the shared phone token."""
    nano = _nano()
    import types
    hub = nano.Hub.__new__(nano.Hub)
    hub.role = "camera"
    hub.helper = types.SimpleNamespace(state={}, host=lambda: None)
    hub.brain = types.SimpleNamespace(keys=lambda: {"PHONE_TOKEN": "shared-tok"})
    monkeypatch.setattr(nano, "env_keys", lambda: {})
    monkeypatch.setattr(nano.glob if hasattr(nano, "glob") else __import__("glob"), "glob", lambda p: [])
    out = "10.0.0.1 dev wlan0 lladdr aa REACHABLE\n10.42.0.232 dev eth0 lladdr 48:b0 REACHABLE\n"
    monkeypatch.setattr(nano.subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=out.encode()))
    assert hub._peer_host() == "10.42.0.232"
    assert hub._peer_token() == "shared-tok"
    hub.helper.state["token"] = "paired"
    assert hub._peer_token() == "paired"


def test_camera_nano_answers_peer_camera_sentences_before_any_answer():
    """Dec 21: B's 'camera health' / 'projector test' got 500 from A: 'Hub' object has no attribute 'tools'
    (only answer() set it, and the camera Nano never runs answer())."""
    nano = _nano()
    import types
    hub = nano.Hub.__new__(nano.Hub)
    hub.helper = types.SimpleNamespace(state={"token": "t"})
    hub._deals_cmd = lambda t: None
    hub._projector_cmd = lambda t: hub.tools.append("projector") or None
    hub._camera_cmd = lambda t: "Camera fine, sir."
    assert hub._from_peer("t", {"cam": "camera health"}) == {"reply": "Camera fine, sir."}


def test_hub_restarts_when_the_speakerphone_is_plugged_back_in():
    nano = _nano()
    emeet = "8\talsa_input.usb-EMEET_OfficeCore_M0_Plus-00.analog-mono\tx\ts16le\tRUNNING\n"
    plain = "4\talsa_input.platform-sound.analog-stereo\tx\ts16le\tSUSPENDED\n"
    assert nano.speakerphone_back("", plain + emeet)
    assert not nano.speakerphone_back("", plain)
    assert not nano.speakerphone_back("alsa_input.usb-EMEET_OfficeCore_M0_Plus-00.analog-mono", plain + emeet)


def test_update_yourself_updates_both_nanos_and_the_pc(monkeypatch):
    """Dec 21: 'update yourself' only updated the Nano that heard it."""
    nano = _nano()
    import types
    hub = nano.Hub.__new__(nano.Hub)
    hub.role = "ai"
    sent = []
    hub._peer = lambda body, timeout=None: sent.append(body) or {"update": "updating"}
    hub.pc = types.SimpleNamespace(up=lambda: True, update=lambda: "is updating")
    hub.update_now = lambda restart_in=0, min_age=0: "Updating now, sir. Back in a moment."
    out = hub.update_everything()
    assert sent == [{"update": 1}]
    assert out == "Updating now, sir. Back in a moment; the camera Nano is updating, the PC is updating."
    hub.update_now = lambda restart_in=0, min_age=0: None
    hub._peer = lambda body, timeout=None: {"update": "current"}
    hub.pc = types.SimpleNamespace(up=lambda: False)
    assert hub.update_everything() == "I'm already up to date, sir; the camera Nano is up to date."
