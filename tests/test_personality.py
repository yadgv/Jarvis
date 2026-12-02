"""Voice and personality settings changed by voice."""
import pytest

import config
from brain import settings
from skills import personality


@pytest.fixture(autouse=True)
def tmp_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    monkeypatch.setattr(config, "VOICES", {"jarvis": "id-1", "deep": "id-2"})


def test_defaults_sound_like_the_butler():
    text = settings.prompt_lines()
    assert "British wit" in text and "1-3 sentences" in text and "never 'sir'" not in text
    assert settings.speed() == 1.0 and settings.voice_id() == "id-1"


def test_changes_are_saved_and_used():
    assert "Saved" in personality.change_setting({"setting": "style", "value": "Casual"})
    assert "Saved" in personality.change_setting({"setting": "call me", "value": "Ziad"})
    assert "Saved" in personality.change_setting({"setting": "speed", "value": "1.2"})
    assert "Saved" in personality.change_setting({"setting": "voice", "value": "deep"})
    text = settings.prompt_lines()
    assert "casually" in text and "'Ziad'" in text and "never 'sir'" in text
    assert settings.speed() == 1.2 and settings.voice_id() == "id-2"
    assert "casual" in personality.get_settings()
    assert "defaults" in personality.change_setting({"setting": "reset"})
    assert settings.get("style") == "butler"


def test_bad_values_are_refused():
    assert "Unknown style" in personality.change_setting({"setting": "style", "value": "pirate"})
    assert "Unknown voice" in personality.change_setting({"setting": "voice", "value": "morgan"})
    assert "must be a number" in personality.change_setting({"setting": "speed", "value": "fast"})
    personality.change_setting({"setting": "speed", "value": "9"})
    assert settings.speed() == settings.MAX_SPEED
    personality.change_setting({"setting": "call_me", "value": "nothing"})
    assert "Don't use 'sir'" in settings.prompt_lines()


def test_fish_request_uses_speed_and_voice(monkeypatch):
    from audio import tts
    personality.change_setting({"setting": "speed", "value": "0.8"})
    seen = {}
    monkeypatch.setattr(tts._http, "post", lambda url, **k: seen.update(k["json"]))
    tts._fish_request("hello", stream=False)
    assert seen["prosody"]["speed"] == 0.8 and seen["reference_id"] == "id-1"


def test_persona_sounds_human_and_stays_short():
    assert "never like an assistant" in config.PERSONA and "honest that you're an AI" in config.PERSONA
    assert config.SYSTEM_PROMPT.startswith(config.PERSONA)
    assert len(config.PERSONA.split()) < 200  # free models: keep it short


def test_stock_assistant_closers_are_dropped():
    from brain import llm
    said = []
    out = list(llm._sentences(["Rain at four, sir. ", "Is there anything else I can help with? ",
                               "Hope this helps!"], said))
    assert out == ["Rain at four, sir."]
    assert list(llm._sentences(["Happy to help, sir."], [])) == ["Happy to help, sir."]


def test_stiff_openers_and_standby_lines_go():
    from brain import llm
    out = list(llm._sentences(["Understood, Ziad; the chart's on the board. ",
                               "Let me know what you'd like next."], []))
    assert out == ["The chart's on the board."]
    assert llm._humanize("Certainly!") == ""


def test_persona_reaches_every_brain():
    from brain import llm, local_llm
    assert config.PERSONA in local_llm.SYSTEM
    assert llm._system_prompt("hi").rstrip().endswith(config.PERSONA_REMINDER)
