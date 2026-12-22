"""Projector wall scenes (projector/wall/) and the wall voice skill (skills/projector_wall.py)."""
import os
import sys
import types
from datetime import datetime, timedelta

import pytest

from projector.wall import art, info, minecraft, mode as wall_mode
from projector.wall.pen import Pen, mix, shade


class FakeCanvas:
    """Same calls as the projector core's canvas; records them."""

    def __init__(self, w=1280, h=720):
        self.width, self.height, self.aspect = w, h, w / h
        self.ops = []

    def __getattr__(self, name):
        if name in ("rect", "circle", "line", "polyline", "text", "image"):
            return lambda *a, **k: self.ops.append((name, a, k))
        raise AttributeError(name)

    def texts(self):
        return [a[2] for n, a, k in self.ops if n == "text"]


@pytest.fixture(autouse=True)
def _projector_here(monkeypatch):
    """These test the wall on this machine, not the tools sent to the room hub."""
    import config
    monkeypatch.setattr(config, "PROJECTOR_ON_HUB", False, raising=False)


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setattr(art, "warm_all", lambda: None)
    monkeypatch.setattr(art, "ensure", lambda *a, **k: False)
    monkeypatch.setattr(art, "folder", lambda: str(tmp_path))
    import config
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path), raising=False)
    monkeypatch.setattr(config, "WALL_MINECRAFT_IMAGE", "", raising=False)


def _mode():
    m = wall_mode.WallMode(live=False)
    m.start()
    return m


def test_colours():
    assert mix("#000000", "#ffffff", 0.5) == "#7f7f7f"
    assert shade("#ff8040", 1.0) == "#ff8040"
    assert shade("#ff8040", 0.0) == "#000000"


def test_every_scene_draws_30_frames():
    m = _mode()
    m.ctx.weather = {"temp": -3, "code": 73, "text": "Snow", "wind": 10, "day": False}
    m.ctx.events = [(datetime.now() + timedelta(minutes=20), "Physics lab")]
    for cls in wall_mode.SCENES:
        m._show(cls.name, fade=False)
        for _ in range(30):
            m.update(1 / 30)
            c = FakeCanvas()
            m.draw_overlay(c)
        assert c.ops, cls.name
        assert len(c.ops) < 400, f"{cls.name} draws too much for 30 fps"
        first = c.ops[0]
        if first[0] == "rect":      # backgrounds are dark: black is invisible on a projector
            assert first[2].get("fill", "#000000") < "#60", cls.name


def test_find_by_spoken_name():
    assert wall_mode.find("northern lights") is wall_mode.ambient.Aurora
    assert wall_mode.find("Minecraft music") is minecraft.MinecraftArt
    assert wall_mode.find("minecraft world") is minecraft.MinecraftWorld
    assert wall_mode.find("the fireplace one") is wall_mode.ambient.Fireplace
    assert wall_mode.find("pomodoro") is info.Pomodoro
    assert wall_mode.find("potato") is None


def test_scene_change_fades_and_remembers(tmp_path):
    m = _mode()
    assert m.set_scene("aurora") == "Aurora"
    assert m.fading == -1
    for _ in range(40):
        m.update(1 / 30)
    assert m.current.name == "aurora" and m.fade == 1.0
    m.live = True
    m.set_scene("lofi")
    for _ in range(40):
        m.update(1 / 30)
    assert wall_mode.load_state()["scene"] == "lofi"
    assert m.next_scene() == wall_mode.find(wall_mode.CYCLE[(wall_mode.CYCLE.index("lofi") + 1)]).title


def test_dim_and_away():
    m = _mode()
    assert m.set_brightness(delta=-0.25) == 75
    assert m.set_brightness(value=0.0) == 10            # never fully off by accident
    m.set_brightness(value=1.0)
    m.ctx.present = False
    for _ in range(300):
        m.update(0.1)
    assert m.away < 0.3                                 # he left: wall dims
    c = FakeCanvas()
    m.draw_overlay(c)
    fills = [k.get("fill") for n, a, k in c.ops if n == "rect" and k.get("fill")]
    assert all(f < "#80" for f in fills)


def test_pen_scales_colours():
    c = FakeCanvas()
    Pen(c, 0.5).rect(0, 0, 1, 1, "#ffffff")
    assert c.ops[0][2]["fill"] == "#7f7f7f"


def test_minecraft_noise_is_stable_and_commands():
    assert minecraft.noise(42, 1) == minecraft.noise(42, 1)
    w = minecraft.MinecraftWorld()
    assert "snow" in w.command("make it snow", None).lower()
    assert w.forced == "snow"
    assert w.command("make it night", None) and minecraft.daylight(minecraft.day_phase(w.t)) < 0.5


def test_minecraft_art_uses_cached_picture(tmp_path, monkeypatch):
    PIL = pytest.importorskip("PIL.Image")
    PIL.new("RGB", (64, 36), "green").save(art.path_for("cherry grove"))
    monkeypatch.setattr(art, "cached", lambda n: art.path_for(n) if n == "cherry grove" else None)
    m = _mode()
    m._show("minecraft", fade=False)
    m.update(0.1)
    c = FakeCanvas()
    m.draw_overlay(c)
    assert any(n == "image" for n, a, k in c.ops)


def test_minecraft_uses_his_own_picture(tmp_path, monkeypatch):
    PIL = pytest.importorskip("PIL.Image")
    import config
    pic = tmp_path / "cabin.jpg"
    PIL.new("RGB", (64, 36), "orange").save(pic)
    monkeypatch.setattr(config, "WALL_MINECRAFT_IMAGE", str(pic))
    warmed = []
    monkeypatch.setattr(art, "warm_all", lambda: warmed.append(1))
    monkeypatch.setattr(art, "ensure", lambda *a, **k: pytest.fail("must not generate"))
    m = _mode()
    m._show("minecraft", fade=False)
    m.update(0.1)
    c = FakeCanvas()
    m.draw_overlay(c)
    assert any(n == "image" for n, a, k in c.ops) and not warmed


def test_minecraft_picture_folder_and_default():
    import config
    assert os.path.isfile(config.WALL_MINECRAFT_IMAGE) or config.WALL_MINECRAFT_IMAGE == ""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assert os.path.isfile(os.path.join(here, "assets", "wall", "minecraft_cabin.jpg"))


def test_minecraft_picture_folder_cycles(tmp_path, monkeypatch):
    PIL = pytest.importorskip("PIL.Image")
    import config
    for n in ("a.png", "b.jpg", "notes.txt"):
        (tmp_path / n).write_bytes(b"x") if n.endswith("txt") else PIL.new("RGB", (8, 8)).save(tmp_path / n)
    monkeypatch.setattr(config, "WALL_MINECRAFT_IMAGE", str(tmp_path))
    s = minecraft.MinecraftArt()
    assert [os.path.basename(p) for p in s.own] == ["a.png", "b.jpg"]
    s.command("next picture", None)
    assert s.i == 1


def test_lyrics_lrc_parsing():
    lrc = "[00:01.00]First line\n[00:05.50][01:00.00]Chorus\n[00:09.00]Last"
    synced = info.parse_lrc(lrc)
    assert synced[0] == (1.0, "First line")
    assert (60.0, "Chorus") in synced
    assert info.current_line(synced, 6.0) == 1


def test_pomodoro_runs_and_breaks():
    p = info.Pomodoro()
    p.enter(None)
    assert p.command("start the focus timer for 50", None).startswith("Focus for 50")
    p.left = 0.5
    p.update(1.0, types.SimpleNamespace())
    assert p.phase == "break" and p.done == 1
    assert "paused" in p.command("pause", None)


def test_now_playing_card_shows_song():
    m = _mode()
    m.music_hint("Sweden", "C418")
    m._show("lofi", fade=False)
    c = FakeCanvas()
    m.draw_overlay(c)
    assert "Sweden" in c.texts() and "C418" in c.texts()


# ---------- the voice skill ----------

@pytest.fixture
def fake_modes(monkeypatch):
    m = _mode()
    mod = types.SimpleNamespace(current=lambda: m, switch=lambda name: None)
    monkeypatch.setitem(sys.modules, "projector.modes", mod)
    import projector
    monkeypatch.setattr(projector, "modes", mod, raising=False)
    return m


def test_skill_scene_and_dim(fake_modes):
    from skills import projector_wall as pw
    assert pw.wall_scene({"action": "show", "scene": "fireplace"}) == "Fireplace on the wall."
    assert pw.wall_scene({"action": "dim"}) == "Wall at 75%."
    assert pw.wall_scene({"action": "brightness", "value": 40}) == "Wall at 40%."
    assert "don't have" in pw.wall_scene({"action": "show", "scene": "potato"})


def test_skill_minecraft_music(fake_modes, monkeypatch):
    from skills import music
    from skills import projector_wall as pw
    asked = {}
    monkeypatch.setattr(music, "play_music", lambda a: asked.update(a) or "Playing: Minecraft.")
    out = pw.minecraft_music({})
    assert "Minecraft" in asked["query"] and "on the wall" in out
    assert fake_modes.ctx.song() == pw.MC_TRACK
    for _ in range(40):
        fake_modes.update(1 / 30)
    assert fake_modes.current.name == "minecraft"


def test_skill_without_projector(monkeypatch):
    from skills import projector_wall as pw
    monkeypatch.setattr(pw, "_wall", lambda start=True: (None, "The projector part of Hikari isn't installed yet."))
    assert "isn't installed" in pw.wall_scene({"action": "next"})
