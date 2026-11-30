"""Fixes from his Nov 30 log."""
import builtins
import os
import sys
import types

from skills import cad, files


def test_3d_save_falls_back_to_home_when_documents_refuses(tmp_path, monkeypatch):
    docs, home = tmp_path / "docs", tmp_path / "home"
    docs.mkdir(exist_ok=True); home.mkdir(exist_ok=True)
    monkeypatch.setattr(files, "_folder", lambda name: str(docs))
    monkeypatch.setattr(os.path, "expanduser", lambda p: str(home))
    real_open = builtins.open

    def fake_open(path, *a, **k):
        if str(path).startswith(str(docs)):
            raise FileNotFoundError(2, "No such file or directory", str(path))
        return real_open(path, *a, **k)
    monkeypatch.setattr(builtins, "open", fake_open)
    path = cad._save("cube(10);", "phone_stand")
    assert path == str(home / "Jarvis 3D" / "phone_stand.scad")
    assert real_open(path).read() == "cube(10);"


def test_3d_save_normal(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "_folder", lambda name: str(tmp_path))
    assert cad._save("x", "a") == str(tmp_path / "Jarvis 3D" / "a.scad")
    assert cad._save("x", "a") == str(tmp_path / "Jarvis 3D" / "a (2).scad")


def test_game_hide_while_modes_is_half_imported(monkeypatch):
    import pytest
    pytest.importorskip("tkinter")
    import gui
    monkeypatch.setitem(sys.modules, "skills.modes", types.ModuleType("skills.modes"))   # no quiet_ui yet
    fake = types.SimpleNamespace(root=None, orbwin=None, hit=None, _gaming=False)
    assert not gui.JarvisWidget._game_hide(fake)
