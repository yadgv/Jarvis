"""B1 (Dec 3): PC Hikari and the room hub read the same persona text from persona/."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_pc_and_hub_share_the_persona():
    import config
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    nano = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nano)
    with open(os.path.join(ROOT, "persona", "persona.txt"), encoding="utf-8") as f:
        text = " ".join(f.read().split())
    assert text and text in config.PERSONA and text in nano.PERSONA
    assert config.PERSONA_REMINDER and config.PERSONA_REMINDER == nano.PERSONA_REMINDER
    system = nano.SYSTEM.format(now="Thursday", extra="")
    assert text in system and system.rstrip().endswith(config.PERSONA_REMINDER)


def test_quick_replies_are_shared():
    """B1 step 2: time/date come from persona/commands.json on both PC and hub, in the same words."""
    from datetime import datetime
    import quick_replies
    from brain import offline
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    nano = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nano)
    now = datetime(2026, 12, 3, 9, 5)
    assert quick_replies.answer("what's the date", "pc", now) == ("date", "It's Thursday the 3rd of December, sir.")
    assert nano.fixed_command("what's the date", now=now) == "It's Thursday the 3rd of December, sir."
    assert nano.fixed_command("what time is it", now=now) == "It's 9:05 AM, sir."
    assert offline._command("hello", macros=False) is None and nano.fixed_command("hello") == "At your service, sir."
    assert quick_replies.answer("what's the time in tokyo", "hub") is None
