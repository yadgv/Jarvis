"""quiet(tag, error): for best-effort code that used to say `except: pass` (A6, Dec 3).

The error is still ignored, but with HIKARI_DEBUG=1 it's printed as "[tag] ignored Error: msg",
so a bug hiding behind one shows up in the log. Convert files one at a time, when touched.
Python 3.8, stdlib only (the hub uses it too).
"""
import os


def quiet(tag, error=None):
    if os.environ.get("HIKARI_DEBUG"):
        print("[{}] ignored {}: {}".format(tag, type(error).__name__ if error else "error", error), flush=True)
