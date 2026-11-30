"""Govee Wi-Fi light (H6004 bulb): on/off, brightness and colour. The work is in govee.py
(shared with the room hub). Plain commands ("lights off") skip the model: brain/offline.py."""
import govee


def _run(a):
    return govee.control(a.get("action", ""), a.get("value"))


SKILLS = [{
    "name": "light",
    "description": ("Control his Govee room light (bulb). action: on, off, brightness (value 1-100), "
                    "colour (value: a colour name like red, blue, warm white) or kelvin (value 2000-9000)."),
    "parameters": {"type": "object", "properties": {
        "action": {"type": "string", "enum": ["on", "off", "brightness", "colour", "kelvin"]},
        "value": {"type": ["string", "integer"], "description": "brightness 1-100, colour name, or kelvin"}},
        "required": ["action"]},
    "run": _run,
}]
