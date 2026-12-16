"""Projected Hikari: the projector core.

Two modes on a second screen (the projector): "wall" (ambient scenes, music
art) and "desk" (projector pointed down, camera tracks hands, objects you
can grab and move). See the vault note "Projector design" for the interface.

    events.py   Event + a thread-safe bus (hand tracker -> display)
    scene.py    Scene and SceneObject (what's drawn, hit tests, events)
    display.py  the borderless fullscreen window on the projector monitor
    modes.py    the mode registry (wall, desk), start/stop/switch
Other folders: wall/ (wall scenes), desk/ (hand tracking + calibration),
apps/ (desk objects).
"""
