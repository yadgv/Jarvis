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
