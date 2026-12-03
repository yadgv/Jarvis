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
