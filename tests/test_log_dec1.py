"""Fixes from his Nov 30 evening log."""
import sys

import pytest

import govee
from skills import browser_bridge


@pytest.fixture(autouse=True)
def fresh():
    govee._last["at"] = 0.0
    yield
    govee._last["at"] = 0.0


@pytest.mark.parametrize("text,want", [
    ("turn my light back on", ("on", None)),
    ("turn my lights down to 50%", ("brightness", 50)),
    ("turn the lights up to 80 percent", ("brightness", 80)),
    ("turn my lights off", ("off", None)),
])
def test_light_phrases(text, want):
    assert govee.parse(text) == want


def test_it_and_them_follow_a_light_command():
    assert govee.parse("turn it back on") is None          # nothing about lights yet
    assert govee.parse("turn my lights off") == ("off", None)
    assert govee.parse("turn them back on actually") == ("on", None)
    assert govee.parse("turn them down to 50%") == ("brightness", 50)
    govee._last["at"] -= govee.FOLLOW_SECONDS + 1
    assert govee.parse("turn it back on") is None          # too long ago


def test_aborted_extension_poll_logs_nothing(capsys):
    server = browser_bridge._Server.__new__(browser_bridge._Server)
    try:
        raise ConnectionAbortedError(10053, "aborted")
    except ConnectionAbortedError:
        server.handle_error(None, ("127.0.0.1", 1))
    assert "Traceback" not in capsys.readouterr().err
