---
type: code
tags: [code, hub]
summary: "Power/heat guard: weak 5 V input, new kernel power warnings or 75 C+ -> eco (camera 1 fps safe mode, tiny.en); 85 C+ -> cool; back to full after 15 calm min"
updated: 2026-12-16
path: hub/power_guard.py
area: hub
aliases: [power_guard.py]
---
# hub-power_guard

`hub/power_guard.py`: `Guard.tick()` every minute (thread `power-guard` in [[hub-nano_hub]]). Reads [[hub-health]] (INA3221 mV, thermal zones minus the PMIC's fixed 100 C, kernel lines from the last 3 min). Levels `full` / `eco` / `cool`; steps down at once, up only after 15 calm minutes. `Hub._power_level` sets `hub_stt.ECO` (tiny.en) and keeps the camera in its safe mode; `cool` also closes previews and says so once a day. Alert key `power` on the OLED/phone. "power mode" / "are you overheating" / "how are you holding up" answers `status()`. Stats page: `power_mode`.

Why (Dec 15, ziad: "push the Nanos to their limits"): MAXN + jetson_clocks stay on, but a weak supply would brown out; the guard sheds load instead of rebooting.

Fix (Dec 15, ziad saw "Power saving: ..."): the guard used health.POWER_WORDS, whose bare "soctherm"/"throttl" match the Nano's normal boot lines, so every boot went to eco. Now `ALARM_WORDS` (under-voltage, over-current, OC ALARM, brownout, throttled) and kernel lines are skipped in the first 5 min of uptime. Real reasons left: "input 4.xx V" = weak supply/thin cable (use a 5 V 4 A barrel jack with J48 jumper), "75 C" = needs a fan.
- Dec 16: `status()` adds the hottest zone ("The hottest part is 52 C."); 'hub temperature' / 'how hot are you' reach it (POWER_ASK in [[hub-nano_hub]]).
