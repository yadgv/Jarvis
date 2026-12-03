"""Recorded-audio tests (C2 in Issues and fix plan): his real voice through
wake word -> speech-to-text -> fast routing, on the PC, with no model and no voice.

Recordings stay OFF the public repo (his voice, family in the background): they live in
memory/test_audio/ (git-ignored) or the folder in HIKARI_TEST_AUDIO. Run locally only;
CI can't run openWakeWord + Whisper cheaply anyway.

    python3.13 audio_tests.py --record wake-time "hey hikari what time is it"
    python3.13 audio_tests.py --record silence --expect-wake no --words "" --seconds 5
    python3.13 audio_tests.py              run every recording, print a table + save a report

cases.txt in that folder, one line per recording (--record writes it for you):
    name | wake | words | tool
  wake   yes / no / - (don't check): should the wake word or his name be heard?
  words  a regex the transcript must match (case ignored); "-" anything; "" must be empty
  tool   what brain/offline.py's fast patterns must run: a tool name, "say", "-" (goes to
         the model) or "*" (don't check)
Good set (20-30): wake + each fast command, Arabic, his name mid-sentence, someone else
talking, TV in the background, silence, a cough.
"""
import argparse
import os
import re
import sys
import time
import wave
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
RATE = 16000


def folder():
    return os.environ.get("HIKARI_TEST_AUDIO") or os.path.join(HERE, "memory", "test_audio")


def load_cases(path):
    cases = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                parts = [p.strip() for p in line.rstrip("\n").split("|")]
                parts += ["-"] * (4 - len(parts))
                cases.append({"name": parts[0], "wake": parts[1] or "-", "words": parts[2], "tool": parts[3] or "*"})
    except OSError:
        pass
    return cases


def read_wav(path):
    import numpy as np
    with wave.open(path, "rb") as w:
        if w.getframerate() != RATE or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError("needs 16 kHz mono 16-bit (record it with --record)")
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)


def write_wav(path, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.astype("int16").tobytes())


def check(case, audio, wake, stt, route):
    """One recording through the pipeline. wake(audio) -> bool, stt(audio) -> text,
    route(text) -> (heard his name, tool or "-"). Returns a result row with any problems."""
    row, problems = {"name": case["name"]}, []
    t = time.perf_counter()
    text = stt(audio)
    row["stt_s"] = round(time.perf_counter() - t, 2)
    named, tool = route(text)
    woken = bool(wake(audio)) or named
    row.update(text=text, woken=woken, tool=tool)
    if case["wake"] in ("yes", "no") and woken != (case["wake"] == "yes"):
        problems.append("woke" if woken else "didn't wake")
    words = case["words"]
    if words == "" and text.strip():
        problems.append("heard words in silence")
    elif words not in ("", "-") and not re.search(words, text, re.I):
        problems.append("words didn't match")
    if case["tool"] != "*" and tool != case["tool"]:
        problems.append("ran {} not {}".format(tool, case["tool"]))
    row["problems"] = problems
    return row


def real_pipeline():
    """The PC's own wake word, Whisper and fast routing (loads the models: run on the PC)."""
    import numpy as np
    import config
    from audio import stt as stt_mod
    from audio import wakeword
    from brain import offline
    import main

    def wake(audio):
        wakeword._model.reset()
        hits = 0
        for i in range(0, len(audio) - 1279, 1280):
            scores = wakeword._model.predict(audio[i:i + 1280])
            hits = hits + 1 if max(scores.values() or [0]) > config.WAKE_THRESHOLD else 0
            if hits >= config.WAKE_CONSECUTIVE_FRAMES:
                return True
        return False

    def stt(audio):
        return stt_mod.transcribe(np.asarray(audio)) or ""

    def route(text):
        named, rest = main.strip_name(text)
        found = offline._command(offline._clean(rest if named else text), macros=False)
        return named, (found[0] if found else "-")

    return wake, stt, route


def run(cases, base, pipeline):
    rows = []
    for case in cases:
        path = os.path.join(base, case["name"] + ".wav")
        try:
            audio = read_wav(path)
        except (OSError, ValueError, EOFError) as e:
            rows.append({"name": case["name"], "problems": ["can't read {}: {}".format(path, e)]})
            continue
        rows.append(check(case, audio, *pipeline))
    return rows


def report(rows, base):
    ok = sum(1 for r in rows if not r["problems"])
    lines = ["# Audio test run {} ({}/{} passed)".format(datetime.now().strftime("%Y-%m-%d %H:%M"), ok, len(rows)), "",
             "| recording | heard | woke | tool | stt s | problems |", "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| {} | {} | {} | {} | {} | {} |".format(
            r["name"], r.get("text", ""), r.get("woken", ""), r.get("tool", ""), r.get("stt_s", ""),
            ", ".join(r["problems"]) or "ok"))
    out = os.path.join(base, "reports")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, datetime.now().strftime("%Y-%m-%d_%H-%M") + ".md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("\nPassed {}/{}. Report: {}".format(ok, len(rows), path))
    return ok == len(rows)


def record(name, words, wake, tool, seconds, base):
    import sounddevice as sd
    import config
    os.makedirs(base, exist_ok=True)
    input("Press Enter, then say it ({} s)...".format(seconds))
    audio = sd.rec(int(seconds * RATE), samplerate=RATE, channels=1, dtype="int16", device=config.MIC_DEVICE)
    sd.wait()
    write_wav(os.path.join(base, name + ".wav"), audio[:, 0])
    with open(os.path.join(base, "cases.txt"), "a", encoding="utf-8") as f:
        f.write("{} | {} | {} | {}\n".format(name, wake, words, tool))
    print("Saved {}.wav and its line in cases.txt (edit the line to tighten the checks).".format(name))


def main_cli(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--record", nargs="+", metavar=("NAME", "WORDS"), help="record a new case from the mic")
    ap.add_argument("--expect-wake", default="yes", help="yes / no / - for --record")
    ap.add_argument("--words", help="regex for --record (default: the words you gave)")
    ap.add_argument("--tool", default="*", help="tool for --record (default: don't check)")
    ap.add_argument("--seconds", type=float, default=4.0)
    a = ap.parse_args(argv)
    base = folder()
    if a.record:
        name = a.record[0]
        words = a.words if a.words is not None else (" ".join(a.record[1:]) or "-")
        record(name, words, a.expect_wake, a.tool, a.seconds, base)
        return 0
    cases = load_cases(os.path.join(base, "cases.txt"))
    if not cases:
        print("No recordings yet in {}. Make some with --record (see the top of this file).".format(base))
        return 0
    return 0 if report(run(cases, base, real_pipeline()), base) else 1


if __name__ == "__main__":
    sys.exit(main_cli())
