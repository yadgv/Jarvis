"""Pictures from a sentence (skills/images.py): free services only, saved to Pictures/Hikari."""
import config
from skills import images


def test_cloudflare_first_then_pollinations(monkeypatch, private_files):
    monkeypatch.setattr(config, "CLOUDFLARE_API_TOKEN", None)
    monkeypatch.setattr(images, "_pollinations", lambda p, s: b"\x89PNG fake")
    monkeypatch.setattr(images, "_open", lambda p: None)
    out = images.make_image({"prompt": "a cat in a spacesuit"})
    assert "Pictures/Hikari" in out
    saved = list((private_files / "Pictures" / "Hikari").iterdir())
    assert saved and saved[0].read_bytes() == b"\x89PNG fake"


def test_all_services_down_says_so(monkeypatch):
    def down(p, s):
        raise RuntimeError("503")
    monkeypatch.setattr(images, "_cloudflare", down)
    monkeypatch.setattr(images, "_pollinations", down)
    assert "couldn't make the picture" in images.make_image({"prompt": "x"})


import pytest  # noqa: E402

from brain import offline  # noqa: E402


@pytest.mark.parametrize("said, prompt", [
    ("make me a cat picture", "cat"),
    ("draw a cat", "a cat"),
    ("generate an image of a cat", "a cat"),
    ("Make me a picture of a cute cat.", "a cute cat"),
    ("can you draw me a picture of a cat", "a cat"),
    ("paint me a dragon", "a dragon"),
])
def test_picture_requests_run_make_image_with_no_model(said, prompt):
    # Dec 10: "make me a picture of a cute cat" got "Sorry, I can't whip up images" from a free model.
    assert offline._command(offline._clean(said), macros=False) == ("make_image", {"prompt": prompt})


@pytest.mark.parametrize("said", ["draw a circuit diagram", "draw the wiring for a servo", "draw a graph of y = x^2",
                                  "take a picture of my screen", "make the picture bigger", "draw it"])
def test_diagrams_and_screens_are_not_pictures(said):
    assert images.parse(offline._clean(said)) is None


def test_draw_a_cat_offers_both_tools():
    import skills
    keep = skills.pick_tools("draw a cat")
    assert {"make_image", "show_diagram"} <= keep


def test_failure_says_why(monkeypatch):
    import requests

    def busy(p, s):
        r = requests.Response()
        r.status_code = 429
        raise requests.HTTPError("429", response=r)

    def slow(p, s):
        raise requests.Timeout("read timed out")
    monkeypatch.setattr(images, "_cloudflare", busy)
    monkeypatch.setattr(images, "_pollinations", slow)
    out = images.make_image({"prompt": "a cat"})
    assert out.startswith("I couldn't make the picture, sir: ") and "took too long" in out


def test_failed_picture_job_is_never_called_done():
    from skills import background
    task = background.Task("make_image", {}, "Making the picture")
    task.state, task.result = "done", "I couldn't make the picture, sir: the free picture service is down. Try again."
    line = background.spoken_result(task)
    assert "is done" not in line and "service is down" in line
