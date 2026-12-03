"""Every line of tests/phrases.txt: the fast no-model patterns must route it as written (B3)."""
import importlib.util
import os
import re
from datetime import datetime

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _lines(device):
    with open(os.path.join(ROOT, "tests", "phrases.txt"), encoding="utf-8") as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                dev, phrase, want = [p.strip() for p in line.split("|", 2)]
                if dev == device:
                    yield phrase, want


@pytest.mark.parametrize("phrase,want", list(_lines("pc")))
def test_pc_phrase(phrase, want):
    from brain import offline
    got = offline._command(offline._clean(phrase), macros=False)
    assert (got[0] if got else "-") == want, phrase


@pytest.fixture(scope="module")
def nano():
    spec = importlib.util.spec_from_file_location("nano_hub", os.path.join(ROOT, "hub", "nano_hub.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("phrase,want", list(_lines("hub")))
def test_hub_phrase(nano, phrase, want, monkeypatch):
    monkeypatch.setattr(nano, "prayer_times", lambda day: {"Fajr": "05:59", "Dhuhr": "12:10", "Asr": "14:30",
                                                           "Maghrib": "16:45", "Isha": "18:10"})
    got = nano.fixed_command(phrase, now=datetime(2026, 12, 3, 19, 30))
    if want == "-":
        assert got is None, phrase
    else:
        assert got and re.search(want, got), (phrase, got)
