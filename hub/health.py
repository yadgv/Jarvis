"""Hub self-check for when nobody can SSH in: power, heat, mic and hearing, in one small dict.

The PC asks for it in its heartbeat ({"health": true} on POST /pc-alive) and logs it as
`[hub health]` lines in jarvis.log, so a log review can see what the hub sees.

  power     board input voltage/current/watts from the Nano's INA3221 (sysfs), if readable
  power_events  kernel lines about under-voltage / over-current / throttling (last 24 h)
  temps     thermal zones in C
  mics      `arecord -l` capture cards (the EMEET should be one)
  hearing   last journal lines of jarvis-hub about Whisper/STT/mic/mute (last 6 h)

Python 3.8, stdlib only. Every part is best-effort and never raises."""
import glob
import os
import subprocess
import time

_cache = {"at": 0.0, "data": None}
CACHE_S = 60

POWER_WORDS = ("under-voltage", "undervoltage", "over-current", "overcurrent", "oc alarm", "throttl",
               "soctherm", "brownout", "power budget")
HEARING_WORDS = ("whisper", "stt", "mic", "mute:", "arecord", "429", "can't hear", "silence", "audio")


def _run(cmd, timeout=8):
    try:
        out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)
        return out.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return ""


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def power():
    """Rail 0 of the Nano's INA3221 is the 5 V input: mV, mA, mW."""
    for dev in sorted(glob.glob("/sys/bus/i2c/drivers/ina3221x/*/iio:device*")):
        v, i, p = (_read(os.path.join(dev, n)) for n in ("in_voltage0_input", "in_current0_input", "in_power0_input"))
        if v or i or p:
            return {"mV": v, "mA": i, "mW": p, "mode": _run(["nvpmodel", "-q"], 4).strip().splitlines()[-1:]}
    return {}


def temps():
    out = {}
    for z in sorted(glob.glob("/sys/devices/virtual/thermal/thermal_zone*")):
        t = _read(os.path.join(z, "temp"))
        if t.lstrip("-").isdigit():
            out[_read(os.path.join(z, "type")) or os.path.basename(z)] = round(int(t) / 1000, 1)
    return out


def _grep(text, words, n):
    lines = [ln.strip()[:220] for ln in text.splitlines() if any(w in ln.lower() for w in words)]
    return lines[-n:]


def report(force=False):
    now = time.time()
    if not force and _cache["data"] is not None and now - _cache["at"] < CACHE_S:
        return _cache["data"]
    data = {"uptime_h": None, "power": {}, "power_events": [], "temps": {}, "mics": [], "hearing": [],
            "load": None, "mem_free_mb": None}
    try:
        data["uptime_h"] = round(float(_read("/proc/uptime").split()[0]) / 3600, 1)
    except (ValueError, IndexError):
        pass
    try:
        data["load"] = os.getloadavg()[0]
    except (OSError, AttributeError):
        pass
    for ln in _read("/proc/meminfo").splitlines():
        if ln.startswith("MemAvailable:"):
            data["mem_free_mb"] = int(ln.split()[1]) // 1024
    data["power"] = power()
    data["temps"] = temps()
    kern = _run(["journalctl", "-k", "--since", "24 hours ago", "--no-pager", "-q"]) or _run(["dmesg"])
    data["power_events"] = _grep(kern, POWER_WORDS, 8)
    data["mics"] = [ln.strip()[:120] for ln in _run(["arecord", "-l"]).splitlines() if ln.startswith("card")]
    hub = _run(["journalctl", "-u", "jarvis-hub", "--since", "6 hours ago", "--no-pager", "-q", "-o", "cat"], 15)
    data["hearing"] = _grep(hub, HEARING_WORDS, 12)
    _cache.update(at=now, data=data)
    return data
