"""Wall pictures: Minecraft-style art from the free picture services, cached on disk.

The first time a picture is wanted it's drawn in the background (Cloudflare or
Pollinations through skills/images.py, free) and saved to memory/wall_art/, so
every later wall start is instant and offline. Until it's ready the scene shows
its own hand-drawn pixel world, so the wall is never blank.
"""
import os
import re
import threading

import config

MINECRAFT = {   # name -> prompt
    "village sunset": "blocky voxel pixel art landscape in the style of Minecraft, a cozy village with oak "
                      "houses on a hill at sunset, warm orange sky, river, soft clouds, cinematic, wide",
    "cherry grove": "blocky voxel pixel art landscape in the style of Minecraft, pink cherry blossom grove "
                    "by a calm lake, mountains, golden hour, peaceful, wide",
    "snowy taiga": "blocky voxel pixel art landscape in the style of Minecraft, snowy spruce taiga at night "
                   "under a full moon and stars, small cabin with glowing windows, wide",
    "ocean cliffs": "blocky voxel pixel art landscape in the style of Minecraft, tall cliffs over a turquoise "
                    "ocean, waterfall, birds, bright day, wide",
    "mountain lake": "blocky voxel pixel art landscape in the style of Minecraft, mountain lake at dawn with "
                     "mist, birch forest, soft light, wide",
    "nether": "blocky voxel pixel art landscape in the style of Minecraft, the Nether, lava falls, glowing "
              "crimson forest, dark red haze, wide",
}

_busy = set()
_lock = threading.Lock()


def folder():
    path = os.path.join(getattr(config, "MEMORY_DIR", "memory"), "wall_art")
    os.makedirs(path, exist_ok=True)
    return path


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "art"


def path_for(name):
    return os.path.join(folder(), slug(name) + ".png")


def cached(name):
    p = path_for(name)
    return p if os.path.exists(p) and os.path.getsize(p) > 1000 else None


def load(name, size=None):
    """PIL image of a cached picture (resized to size), or None."""
    p = cached(name)
    if not p:
        return None
    try:
        from PIL import Image
        img = Image.open(p).convert("RGB")
        return img.resize(size, Image.LANCZOS) if size else img
    except Exception as e:  # noqa: BLE001
        print(f"[wall] can't open {p}: {e}")
        return None


IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def own_pictures():
    """His own Minecraft picture(s) from config WALL_MINECRAFT_IMAGE (a file or a folder), or []."""
    p = os.path.expanduser(getattr(config, "WALL_MINECRAFT_IMAGE", "") or "")
    if not p:
        return []
    if os.path.isdir(p):
        return sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(IMAGE_TYPES))
    if os.path.isfile(p):
        return [p]
    print(f"[wall] WALL_MINECRAFT_IMAGE not found: {p}")
    return []


def load_file(path, size=None):
    """PIL image of any picture file (resized to size), or None."""
    try:
        from PIL import Image
        img = Image.open(path).convert("RGB")
        return img.resize(size, Image.LANCZOS) if size else img
    except Exception as e:  # noqa: BLE001
        print(f"[wall] can't open {path}: {e}")
        return None


def ensure(name, prompt=None, done=None):
    """Draw and cache a picture in the background if it isn't cached yet. True if it's already there."""
    if cached(name):
        return True
    prompt = prompt or MINECRAFT.get(name) or name
    with _lock:
        if name in _busy:
            return False
        _busy.add(name)

    def run():
        try:
            from skills import images
            data, errors = images.draw(prompt, "wide")
            if data:
                with open(path_for(name), "wb") as f:
                    f.write(data)
                print(f"[wall] drew '{name}' for the wall")
                if done:
                    done(name)
            else:
                print(f"[wall] couldn't draw '{name}': {'; '.join(errors) or 'no picture service answered'}")
        finally:
            with _lock:
                _busy.discard(name)
    threading.Thread(target=run, name="wall-art", daemon=True).start()
    return False


def warm_all():
    """Draw every Minecraft picture once, one after another (first wall start)."""
    def run():
        for name in MINECRAFT:
            if not cached(name):
                ev = threading.Event()
                if not ensure(name, done=lambda _n: ev.set()):
                    ev.wait(120)
    threading.Thread(target=run, name="wall-art-warm", daemon=True).start()
