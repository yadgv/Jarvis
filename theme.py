"""Hikari's look, shared by every window (orb, panel, Settings, whiteboard,
HUD) and copied into the phone app's CSS: near-black, a violet glow ramp
built on ziad's colour (148, 0, 211 = #9400d3) with gold as the accent
(gold sits opposite violet on the colour wheel, so it pops), thin HUD lines
and a monospace "tech" font.

Structure inspired by Ultron's JARVIS-style orb and the MIT-licensed
SAGAR-TAMANG/ultron-by-sagar-builds (ideas only, no code).
Change a colour here and every PC window follows.
"""
import sys

IS_WINDOWS = sys.platform == "win32"

# ----- the violet ramp, darkest to hottest -----
BG = "#06020a"        # window background: almost black, a hint of violet
PANEL = "#0e0616"     # raised panels, menus
EDGE = "#2e0f45"      # panel borders, inactive HUD lines
FAINT = "#3d0a5c"     # grid lines, tracks
DIM = "#5a0a8a"       # structure lines
MID = "#9400d3"       # HUD frame lines, buttons
GLOW = "#b44dff"      # the main glow: titles, lines, progress
AMBER = GLOW          # old name, kept so nothing breaks
GOLD = "#ffc94d"      # the accent: highlights, "you", done ticks
HOT = "#f5e6ff"       # the core, hottest bits
TEXT = "#efe2ff"      # body text: pale lavender white
MUTED = "#9a7bb8"     # labels, hints
OK = "#ffc94d"        # a finished job (gold tick)
ERROR = "#ff3d6e"     # something went wrong

# Orb colour per state (Settings > colours can override each one).
ORB = {
    "starting": "#4a2a63",
    "idle": "#9400d3",       # ziad's violet, slow drift
    "listening": "#b44dff",  # brighter violet with gold sparks (gui.py SPARK), ears open
    "thinking": "#ff3df0",   # magenta, fast swirl and glitches
    "speaking": "#e0b0ff",   # bright lavender, pulses with the voice
    "off": "#a8203f",
}

# ----- fonts -----
MONO = "Consolas" if IS_WINDOWS else "DejaVu Sans Mono"
SANS = "Segoe UI" if IS_WINDOWS else "DejaVu Sans"


def rgb(hexcolour, fallback=(180, 77, 255)):
    try:
        h = hexcolour.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except (AttributeError, ValueError, IndexError):
        return fallback
