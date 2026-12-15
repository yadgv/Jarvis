"""No fake action claims: the hub's tool-less chat brain (hub/honesty.py) and the PC brain's _CLAIM check."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hub"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import honesty  # noqa: E402
from brain import llm  # noqa: E402


def test_hub_drops_fake_actions():
    for s in ("Shutting down now, sir.", "Pausing the video now.", "I've added it to your calendar for 3 PM.",
              "Okay, I'm turning off the lights now.", "Done, it's on your calendar.", "I just sent the email, sir.",
              "Sure, I'll pause it right away."):
        text, changed = honesty.fix(s)
        assert changed and text == honesty.HONEST, s


def test_hub_keeps_real_talk():
    for s in ("It's 14 degrees and cloudy, sir.", "Should I add it to your calendar?", "You have swim at 6 PM.",
              "I think the PC is off, sir.", "I'm doing well, thanks.", "I'm starting to think it will rain.", "Your email from Mr. Lee says the test moved."):
        text, changed = honesty.fix(s)
        assert not changed and text == s, s


def test_hub_mixed_reply_keeps_the_rest_once():
    text, changed = honesty.fix("The PC is off, sir. Shutting it down now. Turning off the lights now.")
    assert changed
    assert text == "The PC is off, sir. " + honesty.HONEST


def test_pc_claim_catches_new_phrasings():
    for s in ("Shutting down now.", "I'm pausing the video now.", "Pulling in images now, sir.",
              "I'll add that to your schedule right away.", "Sending it now."):
        assert llm._CLAIM.search(s), s
    assert not llm._CLAIM.search("Shall I pause the video now?")
