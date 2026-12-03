"""Dec 3 (Issues and fix plan C3/C4): per-stage latency and per-tool counts in the Stats log."""
import importlib.util
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_gaps_and_summary():
    import stats_log
    marks = {"speech_end": 10.0, "stt": 10.5, "first_text": 11.2, "first_audio": 11.6}
    assert stats_log.gaps(marks) == {"stt": 500, "think": 700, "voice": 400, "reply": 1600}
    assert stats_log.gaps({"first_text": 1.0, "first_audio": 1.5}) == {"voice": 500}  # typed: no speech
    entries = [{"t": time.time(), "st": {"reply": ms}, "tools": ["weather"]} for ms in (1000, 2000, 3000)]
    entries.append({"t": time.time(), "tools": ["weather", "timer"]})
    s = stats_log.summarize(entries)
    assert s["stages"] == [["reply", 2000, 3000, 3]]
    assert s["tools"] == [("weather", 4), ("timer", 1)]


def test_pc_turn_waits_for_first_audio(tmp_path, monkeypatch):
    import config
    import stats_log
    from brain import usage
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    usage.mark("speech_end")
    usage.mark("stt")
    usage.begin("what's the weather")
    usage.tool("weather")
    usage.mark("first_text")
    usage.end()
    assert stats_log.load(usage.requests_path()) == []  # not until the voice starts
    usage.mark("first_audio")
    (e,) = stats_log.load(usage.requests_path())
    assert e["tools"] == ["weather"] and set(e["st"]) == {"stt", "think", "voice", "reply"}
    # A typed turn next: no stale voice stages carried over.
    usage.begin("typed thing")
    usage.end()
    assert "st" not in stats_log.load(usage.requests_path())[-1]


def test_hub_spoken_turn_has_timings(tmp_path):
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    nano = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nano)
    nano.STATS_FILE = str(tmp_path / "r.jsonl")
    hub = nano.Hub.__new__(nano.Hub)
    hub.brain = type("B", (), {"used": {}})()
    hub._answer = lambda text: (hub.tools.append("lights"), "Done, sir.")[1]
    hub.voice = nano.Voice.__new__(nano.Voice)
    hub.voice._say = lambda text: hub.voice._started()
    t = time.time()
    hub.turn_marks = {"speech_end": t - 1.0, "stt": t - 0.5}
    hub.voice.on_start = hub.spoke
    hub.voice.say(hub.answer("lights on"))
    hub.spoke()
    (e,) = nano.stats_log.load(nano.STATS_FILE)
    assert e["tools"] == ["lights"] and {"stt", "reply"} <= set(e["st"])
    hub.answer("from the phone")  # no voice turn: written right away, no timings
    assert "st" not in nano.stats_log.load(nano.STATS_FILE)[-1]
