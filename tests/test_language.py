"""Arabic mode: Nour (Arabic) and Hikari (English)."""
import pytest

import config
from brain import language


@pytest.fixture(autouse=True)
def english(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path), raising=False)
    monkeypatch.setattr(language, "_current", "en")
    monkeypatch.setattr(config, "AUTO_LANGUAGE", True)
    monkeypatch.setattr(language, "set_language", _set_no_save(language.set_language))


def _set_no_save(real):
    return lambda lang, save=True: real(lang, save=False)


def test_detect():
    assert language.detect("what's the weather") == "en"
    assert language.detect("كيف الطقس اليوم") == "ar"
    assert language.detect("123 ...") is None


def test_names_follow_language():
    assert language.name() == "Hikari"
    language.heard("شو الوقت الحين")
    assert language.current() == "ar" and language.name() == "Nour"
    assert "Nour" in language.prompt_line() and "Arabic" in language.prompt_line()
    language.heard("what time is it")
    assert language.current() == "en"


def test_calling_the_name_picks_language():
    language.heard("Nour")
    assert language.current() == "ar"
    language.heard("Hikari?")
    assert language.current() == "en"
    language.heard("Nour, what time is it")   # English words win over the name
    assert language.current() == "en"


def test_no_auto_switch(monkeypatch):
    monkeypatch.setattr(config, "AUTO_LANGUAGE", False)
    language.heard("مرحبا")
    assert language.current() == "en"


@pytest.mark.parametrize("text,lang", [
    ("speak Arabic", "ar"), ("switch to English", "en"), ("Please talk in Arabic.", "ar"),
    ("تكلم عربي", "ar"), ("كلمني انجليزي", "en"), ("what is Arabic for hello", None),
])
def test_switch_request(text, lang):
    assert language.switch_request(text) == lang


def test_split_runs():
    runs = language.split_runs("Hello in Arabic is مرحبا بك.")
    assert runs == [("en", "Hello in Arabic is"), ("ar", "مرحبا بك.")]
    assert language.split_runs("Just English.") == [("en", "Just English.")]


def test_voice_for_arabic():
    assert language.voice_for("مرحبا") == config.VOICES["nour"]
    assert language.voice_for("hello") != config.VOICES["nour"]


def test_arabic_greetings_count_as_hello():
    from skills import briefing
    for said in ("السلام عليكم", "صباح الخير", "salam alaikum", "good morning hikari", "صباح الخير يا نور"):
        assert briefing.GREETING.match(said), said


def test_study_session_ends_with_blessing(monkeypatch):
    from skills import study
    assert "الله يوفقك" in study.session_done_line(4)
    monkeypatch.setattr(language, "_current", "ar")
    line = study.session_done_line(4)
    assert line.startswith("خلصت") and "الله يوفقك" in line


def test_prayer_lines(monkeypatch):
    from datetime import datetime
    from skills import prayer
    monkeypatch.setattr(prayer, "_load", lambda: {"days": {"2026-11-30": {"Asr": "14:10", "Maghrib": "16:40"}},
                                                    "said": [], "settings": {}})
    now = datetime(2026, 11, 30, 15, 0)
    assert prayer.next_prayer(now)[0] == "Maghrib"
    assert "المغرب" in prayer.prompt_line(now)
    monkeypatch.setattr(language, "_current", "ar")
    assert prayer.reminder_line("Maghrib", datetime(2026, 11, 30, 16, 40), now.replace(hour=16, minute=30)) \
        == "باقي 10 دقائق على صلاة المغرب."


def test_translate(monkeypatch):
    from skills import translate

    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return {"responseData": {"translatedText": "حظا سعيدا"}}
    sent = {}
    monkeypatch.setattr(translate.requests, "get", lambda url, params, timeout: sent.update(params) or R())
    out = translate.translate({"text": "good luck"})
    assert sent["langpair"] == "en|ar" and "حظا سعيدا" in out
    translate.translate({"text": "مرحبا"})
    assert sent["langpair"] == "ar|en"


def test_translate_offline_falls_back(monkeypatch):
    from skills import translate
    monkeypatch.setattr(translate.requests, "get", lambda *a, **k: (_ for _ in ()).throw(OSError()))
    assert "Translate it yourself" in translate.translate({"text": "hello", "to": "arabic"})


def test_translate_tool_offered():
    import skills
    assert "translate" in skills.pick_tools("how do you say good luck in Arabic")
    assert "translate" in skills.pick_tools("ترجم لي هذا")


def test_arabic_speech_goes_to_groq_whisper(monkeypatch):
    import types
    import numpy as np
    from audio import stt
    from brain import network

    class Model:
        def transcribe(self, audio, **k):
            info = types.SimpleNamespace(language="ar", all_language_probs=[("ar", 0.9), ("en", 0.05)])
            return iter([types.SimpleNamespace(text="شو الوقت")]), info
    monkeypatch.setattr(stt, "_model", Model())
    stt._ready.set()
    monkeypatch.setattr(config, "GROQ_API_KEY", "gsk_test", raising=False)
    monkeypatch.setattr(network, "online", lambda: True)
    sent = {}

    class R:
        ok = True

        def json(self):
            return {"text": "كم الساعة الحين؟"}
    import requests
    monkeypatch.setattr(requests, "post", lambda url, **k: sent.update(k["data"]) or R())
    assert stt.transcribe(np.zeros(16000, np.float32)) == "كم الساعة الحين؟"
    assert "language" not in sent and stt.last_language == "ar"


def test_arabic_is_never_sent_to_the_small_local_model():
    from brain import local_llm
    assert not local_llm.is_easy("شو الوقت")
