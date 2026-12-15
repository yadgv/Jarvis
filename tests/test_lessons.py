"""Learning from corrections (brain/lessons.py)."""
import threading

import config
from brain import lessons, llm


def test_spots_corrections_only():
    for s in ("No, that's wrong", "I said Tuesday, not Thursday", "that's not what I asked", "stop adding gym on Sundays",
              "you got it wrong", "nope, the other one", "why did you open YouTube"):
        assert lessons.is_correction(s), s
    for s in ("what's the weather", "play some music", "know any good movies", "tell me a joke"):
        assert not lessons.is_correction(s), s


def test_clean():
    assert lessons.clean("none") == ""
    assert lessons.clean('Lesson: "When he says my playlist, use Apple Music."\nextra') == \
        "When he says my playlist, use Apple Music."


def test_add_dedupes_and_relevant_picks_matching():
    assert lessons.add("When he says my playlist, use Apple Music, not YouTube.")
    assert not lessons.add("When he says my playlist use Apple Music not YouTube")
    assert lessons.add("His swim practice is on Tuesdays, not Thursdays.")
    assert len(lessons.load()) == 2
    got = lessons.relevant("play my playlist")
    assert got[0].startswith("When he says my playlist")
    assert "Lessons from his past corrections" in lessons.prompt_lines("playlist")


def test_learn_in_background(monkeypatch):
    monkeypatch.setattr(config, "LESSONS", True)
    seen = {}

    def fake_complete(system, user, **kw):
        seen.update(kw, user=user)
        return "When he asks for his playlist, play it from Apple Music."
    monkeypatch.setattr(llm, "complete", fake_complete)
    lessons.learn("no, I said Apple Music", [{"role": "user", "content": "play my playlist"},
                                             {"role": "assistant", "content": "Playing on YouTube. [tools used: x]"}])
    for t in threading.enumerate():
        if t.name == "lessons":
            t.join(5)
    assert seen["free_only"] is True and "[tools used" not in seen["user"]
    assert lessons.load()[-1]["lesson"].startswith("When he asks for his playlist")


def test_learn_skips_normal_turns(monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda *a, **k: 1 / 0)
    lessons.learn("what's the time", [{"role": "user", "content": "x"}, {"role": "assistant", "content": "y"}])
    assert lessons.load() == []
