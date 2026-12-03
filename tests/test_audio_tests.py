"""audio_tests.py (C2): the runner works; the real recordings stay local (never in the repo)."""
import os
import subprocess

import numpy as np

import audio_tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_runner_checks_wake_words_and_tool(tmp_path):
    base = str(tmp_path)
    audio_tests.write_wav(os.path.join(base, "time.wav"), np.ones(16000, dtype=np.int16))
    audio_tests.write_wav(os.path.join(base, "quiet.wav"), np.zeros(16000, dtype=np.int16))
    with open(os.path.join(base, "cases.txt"), "w") as f:
        f.write("# comment\ntime | yes | what time | say\nquiet | no | | *\nmissing | - | - | *\n")
    heard = {1: "Hikari, what time is it?", 0: "you"}
    pipeline = (lambda a: False, lambda a: heard[int(a.max())],
                lambda t: (t.lower().startswith("hikari"), "say" if "time" in t else "-"))
    rows = audio_tests.run(audio_tests.load_cases(os.path.join(base, "cases.txt")), base, pipeline)
    assert rows[0]["problems"] == [] and rows[0]["woken"]
    assert rows[1]["problems"] == ["heard words in silence"]
    assert "can't read" in rows[2]["problems"][0]
    assert not audio_tests.report(rows, base)
    assert os.listdir(os.path.join(base, "reports"))


def test_recordings_are_git_ignored():
    path = os.path.join(audio_tests.folder(), "x.wav")
    r = subprocess.run(["git", "-C", ROOT, "check-ignore", "-q", path])
    assert r.returncode == 0, "test recordings must never be committed (public repo)"
