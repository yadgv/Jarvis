"""Hikari's look, shared by every window (orb, panel, Settings, whiteboard,
HUD) and copied into the phone app's CSS: near-black, an amber/gold glow
ramp, thin HUD lines and a monospace "tech" font.

Inspired by Ultron's JARVIS-style orb and the MIT-licensed
SAGAR-TAMANG/ultron-by-sagar-builds amber ramp (ideas only, no code).
Change a colour here and every PC window follows.
"""
import sys

IS_WINDOWS = sys.platform == "win32"

# ----- the amber ramp, darkest to hottest -----
BG = "#050302"        # window background: almost black, a hint of warmth
PANEL = "#0d0905"     # raised panels, menus
EDGE = "#3a2410"      # panel borders, inactive HUD lines
FAINT = "#553300"     # grid lines, tracks
DIM = "#884400"       # structure lines
MID = "#dd7700"       # HUD frame lines, buttons
AMBER = "#ffaa30"     # the main glow: titles, accents, progress
GOLD = "#ffcc66"      # highlights
HOT = "#fff0cc"       # the core, hottest bits
TEXT = "#ffe6bf"      # body text: warm off-white
MUTED = "#b8884f"     # labels, hints
OK = "#ffcc66"        # a finished job (gold tick)
ERROR = "#ff4a32"     # something went wrong

# Orb colour per state (Settings > colours can override each one).
ORB = {
    "starting": "#6b4a24",
    "idle": "#e0902c",       # dim amber, slow drift
    "listening": "#ffd77a",  # pale gold, ears open
    "thinking": "#ff6a1a",   # ember orange, fast swirl and glitches
    "speaking": "#ffb43c",   # bright amber, pulses with the voice
    "off": "#a8321e",
}

# ----- fonts -----
MONO = "Consolas" if IS_WINDOWS else "DejaVu Sans Mono"
SANS = "Segoe UI" if IS_WINDOWS else "DejaVu Sans"


def rgb(hexcolour, fallback=(255, 170, 48)):
    try:
        h = hexcolour.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except (AttributeError, ValueError, IndexError):
        return fallback
