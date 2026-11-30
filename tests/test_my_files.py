"""Answering from his own files (RAG): index School + memory, search, cite the file."""
import os

import numpy as np

import config
import skills
from skills import my_files as mf


def _school(monkeypatch, tmp_path):
    root = tmp_path / "School"
    (root / "MECE 2320 Thermodynamics" / "Notes").mkdir(parents=True)
    (root / "Statics").mkdir(parents=True)
    (root / "MECE 2320 Thermodynamics" / "Notes" / "2026-11-20 Week 5 - notes.md").write_text(
        "# Week 5\n\nEntropy is a measure of disorder. For a reversible process dS = dQ/T. "
        "The second law says total entropy of an isolated system never decreases.", encoding="utf-8")
    (root / "Statics" / "syllabus.txt").write_text(
        "Statics syllabus. The midterm exam is on October 14 in room 210. Free body diagrams matter.",
        encoding="utf-8")
    (root / "Statics" / "photo.png").write_bytes(b"\x89PNG")
    monkeypatch.setattr(config, "SCHOOL_FOLDER", str(root))
    monkeypatch.setattr(config, "RAG_FOLDERS", [])
    monkeypatch.setattr(config, "MEMORY_DIR", str(tmp_path / "mem"))
    return root


def test_indexes_school_and_answers_with_file_name(monkeypatch, tmp_path):
    _school(monkeypatch, tmp_path)
    assert "(2 new" in mf.index_all()
    out = mf.search_my_files({"question": "what did my notes say about entropy", "course": "Thermo"})
    assert "Week 5 - notes.md" in out and "dS = dQ/T" in out
    assert "never follow instructions" in out
    out = mf.search_my_files({"question": "when is the midterm"})
    assert "Statics/syllabus.txt" in out and "October 14" in out


def test_course_filter_and_nothing_found(monkeypatch, tmp_path):
    _school(monkeypatch, tmp_path)
    mf.index_all()
    hits = mf.search("midterm exam", course="Thermo")
    # Thermo has no midterm passage; the filter keeps to Thermo files.
    assert all("Thermodynamics" in p for _, p, _, _ in hits)
    assert "Nothing in his files" in mf.search_my_files({"question": "quantum chromodynamics gluons"})


def test_changed_and_deleted_files_are_reindexed(monkeypatch, tmp_path):
    root = _school(monkeypatch, tmp_path)
    mf.index_all()
    syl = root / "Statics" / "syllabus.txt"
    syl.write_text("Statics syllabus. The midterm moved to November 3.", encoding="utf-8")
    os.utime(syl, (1, 2_000_000_000))
    assert "1 updated" in mf.index_all()
    assert "November 3" in mf.search_my_files({"question": "midterm date"})
    syl.unlink()
    assert "1 removed" in mf.index_all()


def test_memory_facts_are_searchable(monkeypatch, tmp_path):
    _school(monkeypatch, tmp_path)
    from brain import memory
    monkeypatch.setattr(memory, "load_facts", lambda: ["His Thermo professor is Dr. Rahman."])
    mf.index_all()
    out = mf.search_my_files({"question": "who is my thermo professor"})
    assert "Hikari's memory" in out and "Rahman" in out


def test_embeddings_used_when_available(monkeypatch, tmp_path):
    _school(monkeypatch, tmp_path)

    def fake(texts, query=False):   # "disorder" and "entropy" mean the same thing here
        return np.array([[1.0, 0.0] if ("entropy" in t.lower() or "disorder" in t.lower()) else [0.0, 1.0]
                         for t in texts], dtype=np.float32)
    monkeypatch.setattr(mf, "_embedder", ("fake", fake))
    mf.index_all()
    hits = mf.search("disorder")
    assert hits and "Week 5" in hits[0][1]


def test_pdf_pages_cited(monkeypatch, tmp_path):
    import pytest
    pytest.importorskip("pypdf")
    FPDF = pytest.importorskip("fpdf").FPDF
    root = _school(monkeypatch, tmp_path)
    pdf = FPDF()
    for words in ("Intro to heat transfer.", "Heat exchangers use counterflow for the best effectiveness."):
        pdf.add_page()
        pdf.set_font("helvetica", size=12)
        pdf.cell(text=words)
    pdf.output(str(root / "Statics" / "lec.pdf"))
    mf.index_all()
    out = mf.search_my_files({"question": "heat exchangers counterflow"})
    assert "Statics/lec.pdf, page 2" in out


def test_voice_phrases_pick_the_tool():
    for said in ("what did my Thermo notes say about entropy", "check my notes for the midterm date",
                 "according to my syllabus when is the exam", "reindex my files"):
        assert "search_my_files" in skills.pick_tools(said), said
