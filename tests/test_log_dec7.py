"""Dec 7 log: a cold local model took 47 s, and a refused screen file job was reported as saved."""
from brain import local_llm
from skills import computer


def test_local_model_gives_up_quickly():
    assert local_llm.target()["timeout"][1] <= 15


def test_file_job_refusal_says_nothing_was_saved():
    out = computer.use_computer({"task": "Create a text file named 'exam_notes.txt' on the Desktop"})
    assert "no file was saved" in out and "make_file" in out
