"""The hub's OLED face: frames are drawn with no screen attached."""
import ast
import importlib
import os
import sys
from datetime import datetime

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOW = datetime(2026, 12, 2, 9, 30)  # minute 30: no burn-in shift


def _oled():
    pytest.importorskip("PIL")
    pytest.importorskip("numpy")
    sys.path.insert(0, os.path.join(ROOT, "hub"))
    return importlib.import_module("oled")


def _lit(img):
    return sum(1 for b in img.convert("L").tobytes() if b)


def test_oled_is_python_38():
    with open(os.path.join(ROOT, "hub", "oled.py")) as f:
        ast.parse(f.read(), feature_version=(3, 8))


def test_each_state_draws_something_different():
    oled = _oled()
    fonts = oled.load_fonts()
    shots = {s: oled.frame(s, "", "", NOW, 1.0, fonts).tobytes()
             for s in ("idle", "listening", "thinking", "speaking")}
    assert len(set(shots.values())) == 4
    for s in shots:
        assert _lit(oled.frame(s, "", "", NOW, 1.0, fonts)) > 50, s


def test_idle_blinks_and_takes_turns_with_the_clock():
    oled = _oled()
    fonts = oled.load_fonts()
    open_eyes = oled.frame("idle", now=NOW, t=1.0, fonts=fonts)
    shut = oled.frame("idle", now=NOW, t=4.05, fonts=fonts)
    clock = oled.frame("idle", now=NOW, t=oled.IDLE_EYES + 1.0, fonts=fonts)
    assert _lit(shut) < _lit(open_eyes) / 4
    assert clock.tobytes() != open_eyes.tobytes()
    assert oled.frame("idle", now=NOW, t=1.0, fonts=fonts).tobytes() == open_eyes.tobytes()


def test_thinking_and_speaking_move():
    oled = _oled()
    fonts = oled.load_fonts()
    for s in ("thinking", "speaking"):
        a = oled.frame(s, "", "", NOW, 0.1, fonts).tobytes()
        b = oled.frame(s, "", "", NOW, 0.5, fonts).tobytes()
        assert a != b, s


def test_long_song_scrolls_along_the_bottom():
    oled = _oled()
    fonts = oled.load_fonts()
    song = "A very long song title that cannot possibly fit on the little screen"
    a = oled.frame("idle", song=song, now=NOW, t=1.0, fonts=fonts)
    b = oled.frame("idle", song=song, now=NOW, t=1.5, fonts=fonts)
    bottom = (0, 51, 128, 64)
    assert a.crop(bottom).tobytes() != b.crop(bottom).tobytes()
    assert _lit(a.crop(bottom)) > 0


def test_words_show_under_the_face():
    oled = _oled()
    fonts = oled.load_fonts()
    quiet = oled.frame("speaking", "", "", NOW, 1.0, fonts)
    talking = oled.frame("speaking", "The lights are off, sir.", "", NOW, 1.0, fonts)
    assert _lit(talking.crop((0, 34, 128, 64))) > _lit(quiet.crop((0, 34, 128, 64)))
