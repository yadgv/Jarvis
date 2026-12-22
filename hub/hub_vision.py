"""The hub looking at a webcam picture with a free vision model (no PC needed): "what's this?", "read this".

The models (Gemini, Groq, GitHub Models) are asked by camera.free_look: the next one as soon as one is slow. They can
be changed in keys.env: HUB_GEMINI_VISION_MODEL, HUB_GROQ_VISION_MODEL. The picture is sent once and never saved.
Runs on Python 3.8 (the Nano)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import camera  # noqa: E402

SYSTEM = ("You are Hikari, a voice assistant looking through the room webcam for ziad. Answer in one to three "
          "short spoken sentences, no markdown. If asked to read something, read the text exactly. Call him sir.")


def look(pic, question, keys, log=print):
    """The first free model's answer about the picture, or a sentence saying why there's none."""
    if not pic:
        return "I couldn't get a picture from the camera, sir."
    if not camera.vision_targets(keys):
        return "I need GEMINI_API_KEY or GROQ_API_KEY in keys.env to look at pictures, sir."
    question = (question or "What's this?").strip()[:300]
    return camera.free_look(pic, question, keys, system=SYSTEM, log=log) or \
        "The free vision models didn't answer just now, sir. Try again in a minute."
