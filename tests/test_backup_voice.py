"""The hub's natural offline voice when Fish is down (hub/backup_voice.py)."""
import importlib.util
import os

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def bv(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("backup_voice", os.path.join(ROOT, "hub", "backup_voice.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "DIR", str(tmp_path))
    return mod


def _tts(samples):
    return type("T", (), {"generate": lambda self, t: type("A", (), {"samples": samples})()})()


def test_speaks_and_loads_once(bv, monkeypatch):
    loads = []
    monkeypatch.setattr(bv, "installed", lambda: True)
    monkeypatch.setattr(bv, "_load", lambda: loads.append(1) or _tts([0.0, 0.5, 2.0]))
    out = np.frombuffer(bv.pcm("hi"), dtype="<i2")
    assert list(out) == [0, 16383, 32767]
    assert bv.pcm("again") and len(loads) == 1


def test_missing_or_broken_falls_through(bv, monkeypatch):
    assert bv.pcm("hi") is None  # not installed
    tries = []
    monkeypatch.setattr(bv, "installed", lambda: True)
    monkeypatch.setattr(bv, "_load", lambda: tries.append(1) or 1 / 0)
    assert bv.pcm("hi", lambda *a: None) is None and bv.pcm("hi") is None
    assert len(tries) == 1


def test_only_the_nanos_install_it(bv, monkeypatch):
    monkeypatch.setattr(bv.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(bv.subprocess, "run", lambda *a, **k: pytest.fail("pip ran"))
    assert bv.install() is False


def test_damaged_download_is_refused(bv, monkeypatch, tmp_path):
    import requests

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def raise_for_status(self):
            pass

        def iter_content(self, n):
            return [b"junk"]
    monkeypatch.setattr(bv.platform, "machine", lambda: "aarch64")
    monkeypatch.setattr(bv.importlib.util, "find_spec", lambda n: object())
    monkeypatch.setattr(requests, "get", lambda *a, **k: R())
    logs = []
    assert bv.install(logs.append) is False
    assert any("damaged" in x for x in logs) and not (tmp_path / "new").exists() and not (tmp_path / bv.NAME).exists()
