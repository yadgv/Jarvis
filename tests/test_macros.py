"""Voice macros: saved and run with no model."""
import config
import skills
from brain import offline
from skills import macros


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    ran = []
    real = skills.run
    monkeypatch.setattr(skills, "run", lambda n, a: ran.append((n, a)) or
                        ("Opened." if n == "open_app" else real(n, a)))
    return ran


def test_split_steps_carries_the_verb():
    assert macros.split_steps("open canvas, apple music and notes then lock the screen") == [
        "open canvas", "open apple music", "open notes", "lock the screen"]


def test_define_and_run_without_a_model(tmp_path, monkeypatch):
    ran = _setup(tmp_path, monkeypatch)
    reply, tool = offline.quick("Jarvis, when I say 'study time', open Canvas, Apple Music and Notes.")
    assert tool == "save_macro" and "study time" in reply
    assert macros._load()["study time"]["steps"] == ["open canvas", "open apple music", "open notes"]
    reply, tool = offline.quick("Study time")
    assert tool == "run_macro" and "All set" in reply
    assert [a["name"] for n, a in ran if n == "open_app"] == ["canvas", "apple music", "notes"]
    assert offline.quick("run study time")[1] == "run_macro"


def test_other_phrasings_list_and_delete(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    assert offline._command("make a shortcut called game night that opens steam and discord") == (
        "save_macro", {"phrase": "game night", "steps": ["open steam", "open discord"]})
    assert offline._command("when i say focus time open notes and volume 20") == (
        "save_macro", {"phrase": "focus time", "steps": ["open notes", "volume 20"]})
    assert offline._command("create a macro called game night: open steam and discord")[0] == "save_macro"
    skills.run("save_macro", {"phrase": "Game Night", "steps": ["open steam", "open discord"]})
    assert "game night" in offline.quick("what macros do I have")[0]
    assert offline.quick("delete the game night macro")[1] == "delete_macro"
    assert macros._load() == {}


def test_canvas_falls_back_to_its_url(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    monkeypatch.setattr(config, "CANVAS_URL", "https://school.instructure.com")
    opened = []
    from skills import quick_actions
    monkeypatch.setattr(quick_actions, "open_url", lambda u, b="": opened.append(u) or "Opened.")
    monkeypatch.setattr(skills, "run", lambda n, a: "I don't know an app called canvas.")
    macros.save_macro({"phrase": "school", "steps": ["open canvas"]})
    assert "All set" in macros.run_macro({"phrase": "school"})
    assert opened == ["https://school.instructure.com"]


def test_no_macros_means_no_change(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path))
    assert offline._command("open notepad") == ("open_app", {"name": "notepad"})
