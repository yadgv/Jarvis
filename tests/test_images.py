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
