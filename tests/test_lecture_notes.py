"""Lecture/meeting notes: transcript as it goes, then summary and to-dos in School."""
import os

import numpy as np

import config
import skills
from skills import lecture_notes as ln

NOTES = ("## Summary\nEntropy lecture.\n## Key points\n- dS = dQ/T\n"
         "## To-dos\n- [ ] Problem set 4 (due Friday)\n- [ ] Read chapter 7\n## Dates and deadlines\n- Friday: PS4\n")


def _fake_session(monkeypatch, tmp_path, speech):
    monkeypatch.setattr(config, "SCHOOL_FOLDER", str(tmp_path / "School"))
    monkeypatch.setattr(ln, "CHUNK_SECONDS", 1)

    def fake_mic(s):
        for _ in range(4):
            s.audio.put(("mic", np.full(ln.RATE // 2, 0.1, dtype=np.float32)))
        s.stop.wait(5)
    monkeypatch.setattr(ln, "_mic_reader", fake_mic)
    monkeypatch.setattr(ln, "_transcribe", lambda audio: speech)


def test_start_stop_writes_transcript_notes_and_todos(monkeypatch, tmp_path):
    _fake_session(monkeypatch, tmp_path, "Today entropy. Problem set four is due Friday.")
    (tmp_path / "School" / "MECE 2320 Thermodynamics").mkdir(parents=True)
    seen = {}

    def fake_complete(system, user, **k):
        seen["user"] = user
        return NOTES
    from brain import llm
    monkeypatch.setattr(llm, "complete", fake_complete)
    out = ln.start_notes({"course": "thermo", "title": "Week 5"})
    assert "Taking notes on 'Week 5'" in out
    assert "Already taking notes" in ln.start_notes({})
    import time
    time.sleep(1.5)
    out = ln.stop_notes()
    assert "Problem set 4 (due Friday)" in out and "Read chapter 7" in out
    folder = tmp_path / "School" / "MECE 2320 Thermodynamics" / "Notes"   # matched the Canvas folder
    names = sorted(os.listdir(folder))
    assert any(n.endswith("Week 5 - transcript.txt") for n in names)
    notes = [n for n in names if n.endswith(" - notes.md")][0]
    text = (folder / notes).read_text(encoding="utf-8")
    assert "# Week 5" in text and "## To-dos" in text
    assert "entropy" in seen["user"]
    assert "not taking notes" in ln.stop_notes().lower()


def test_summary_fails_keeps_transcript_and_retries(monkeypatch, tmp_path):
    _fake_session(monkeypatch, tmp_path, "Meeting about the robot arm, Sam sends the CAD by Monday.")
    from brain import llm

    def offline(*a, **k):
        raise RuntimeError("offline")
    monkeypatch.setattr(llm, "complete", offline)
    ln.start_notes({"source": "mic", "title": "Team meeting"})
    import time
    time.sleep(1.5)
    out = ln.stop_notes()
    assert "saved the transcript" in out and "summarize my last notes" in out
    monkeypatch.setattr(llm, "complete", lambda *a, **k: NOTES)
    assert "Notes written" in ln.summarize_notes()
    assert any(p.name.endswith("notes.md") for p in (tmp_path / "School" / "Notes").iterdir())


def test_long_transcript_is_summarized_in_pieces(monkeypatch):
    calls = []
    from brain import llm
    monkeypatch.setattr(llm, "complete", lambda system, user, **k: calls.append(system) or "- point")
    ln.summarize("words here\n" * 3000, "Long class")
    assert calls.count(ln.PIECE_SYSTEM) >= 2 and calls[-1] == ln.NOTES_SYSTEM


def test_quiet_minute_is_skipped():
    assert ln._transcribe(np.zeros(ln.RATE * 2, dtype=np.float32)) == ""


def test_tools_offered_for_notes_requests():
    for said in ("take notes on this lecture", "stop taking notes", "summarize my last notes"):
        assert "start_notes" in skills.pick_tools(said)
