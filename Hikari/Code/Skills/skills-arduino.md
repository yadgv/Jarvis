---
type: code
area: skills
path: skills/arduino.py
summary: "Talking to an Arduino over USB (works the same on Windows and the Pi)"
aliases: [arduino.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/arduino.py

Talking to an Arduino over USB (works the same on Windows and the Pi).

## Docstring (more)
Flash hardware/arduino/jarvis_bridge/jarvis_bridge.ino, plug the board in and
Hikari finds it. Name what's wired to it in config.py (ARDUINO_DEVICES for
things to switch, ARDUINO_SENSORS for things to read), then say
"turn on the desk lamp" or "what's the light level?".

The protocol is one line of text each way, so it's easy to add your own
commands to the sketch:
    PING                -> PONG jarvis-bridge 1
    ON 7 / OFF 7        -> OK
    PWM 9 128           -> OK            (0-255, PWM pins only)
    SERVO 9 90          -> OK            (0-180 degrees)
    TONE 8 880 200      -> OK            (frequency Hz, milliseconds)
    READ A0 / READ 4    -> OK 512        (analog 0-1023, digital 0/1)
    anything else       -> whatever your sketch answers (ERR ... for unknown)

## Public names
- `find_port`
- `send`
- `arduino`

## Tests
`tests/test_arduino.py`

## Lines
165

Part of [[Skills]]
