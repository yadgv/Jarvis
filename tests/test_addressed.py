"""Dec 8: knowing when he's being talked to. Two readings for a name wake, a check on what follows
a bare-name wake (PC and hub), and the hub's mute."""
import importlib.util
import os
import sys
import types

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hub"))
import mute  # noqa: E402


def _nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_name_check_drops_what_whisper_thinks_is_not_speech(monkeypatch):
    from audio import stt

    class Model:
        def transcribe(self, audio, **k):
            return iter([types.SimpleNamespace(text="Nour.", no_speech_prob=0.9)]), None
    monkeypatch.setattr(stt, "_model", Model())
    stt._ready.set()
    assert stt.transcribe(np.zeros(8000, np.float32), hints=False, name_check=True) == ""


def test_second_reading_without_hint(monkeypatch):
    import config
    import test_wake_on_name as t
    oww = types.ModuleType("openwakeword")
    oww.utils = types.SimpleNamespace(download_models=lambda: None)
    model_mod = types.ModuleType("openwakeword.model")
    model_mod.Model = t.FakeModel
    monkeypatch.setitem(sys.modules, "openwakeword", oww)
    monkeypatch.setitem(sys.modules, "openwakeword.model", model_mod)
    monkeypatch.delitem(sys.modules, "audio.wakeword", raising=False)
    monkeypatch.setattr(config, "WAKE_VERIFIER", None)
    ww = importlib.import_module("audio.wakeword")
    from audio import stt
    readings = {}
    monkeypatch.setattr(stt, "transcribe", lambda a, hints=True, name_check=False, name_hint=True:
                        readings["hint" if name_hint else "plain"])
    monkeypatch.setattr(ww, "_switch_for", lambda lang: None)
    word = np.ones(8000, np.int16)
    try:
        readings.update(hint="Nour.", plain="Hmm.")
        assert not ww._heard_name(word)          # the hint made it up
        readings.update(hint="Hikari.", plain="Hi Carrie.")
        assert ww._heard_name(word)
        readings.update(hint="Nour.", plain="No.")
        assert not ww._heard_name(word)
        readings.update(hint="Ya Nour.", plain="Ya Noor.")
        assert ww._heard_name(word)
    finally:
        sys.modules.pop("audio.wakeword", None)


def test_name_wake_note_lets_him_stay_quiet():
    from brain import llm
    assert "[ignore]" in llm.NAME_WAKE_NOTE


def test_hub_checks_what_follows_a_bare_name():
    nano = _nano()
    yes, no = (lambda *a: True), (lambda *a: False)
    assert nano.woke_for_me("turn the lights off", {}, ask=yes)
    assert not nano.woke_for_me("yeah i have the doc open", {}, ask=no)
    assert nano.woke_for_me("Hikari, what's the weather", {}, ask=no)   # used his name again
    assert not nano.woke_for_me("thank you", {}, ask=yes)              # Whisper's silence phrase
    assert nano.woke_for_me("what time is it", {}, ask=lambda *a: None)  # no key: benefit of the doubt


def test_hub_skips_chatter_after_a_false_name_wake(monkeypatch):
    import test_room_hub as r
    nano = _nano()
    monkeypatch.setattr(nano, "_wake_judge", lambda text, keys: False)
    hub, said = r._talking_hub(nano, monkeypatch, ["all representatives are still busy"], ["Sure, sir."])
    hub.name_wake = True
    hub.converse()
    assert said == []


def test_mute_commands():
    assert mute.command("Mute") == ("mute", None)
    assert mute.command("stop listening for 20 minutes") == ("mute", 1200)
    assert mute.command("mute for an hour") == ("mute", 3600)
    assert mute.command("unmute") == ("unmute", None)
    assert mute.command("start listening") == ("unmute", None)
    assert mute.command("mute the tv") is None
    assert mute.command("what's on mute") is None


def test_mute_state_timer_and_restart(tmp_path):
    now = [1000.0]
    changes = []
    path = str(tmp_path / "muted.json")
    m = mute.Mute(path, on_change=changes.append, clock=lambda: now[0])
    assert m.handle("mute for 10 minutes") == "Muted for 10 minutes, sir."
    assert m.active() and mute.Mute(path, clock=lambda: now[0]).active()  # survives a restart
    now[0] += 601
    assert not m.active() and changes == [True, False]
    m.handle("stop listening")
    now[0] += 10 ** 6
    assert m.active()                                       # no timer: until unmuted
    assert m.handle("unmute") == "Listening again, sir." and not m.active()


def test_hub_answers_mute_without_a_model(tmp_path, monkeypatch):
    nano = _nano()
    hub = nano.Hub.__new__(nano.Hub)
    hub.mute = mute.Mute(str(tmp_path / "m.json"))
    hub.brain = types.SimpleNamespace(used={})
    hub._answer = lambda text: "model reply"
    import stats_log
    import chat_log
    monkeypatch.setattr(stats_log, "record", lambda *a, **k: None)
    monkeypatch.setattr(chat_log, "record", lambda *a, **k: None)
    assert hub.answer("unmute", "phone") == "I'm already listening, sir."
    assert hub.answer("mute", "voice").startswith("Muted") and hub.muted()
    assert hub.answer("what time is it") == "model reply"
