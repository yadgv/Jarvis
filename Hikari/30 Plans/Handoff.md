---
type: log
tags: [handoff, ai]
summary: "Current task baton between Claude and Gemini; read first, update when you stop"
updated: 2026-12-07
---
# Handoff

Overwrite this when you stop working. Keep it short.

- **Agent:** Claude
- **Task:** Dec 7: phone presence for the hub (`hub/phone_presence.py`, PR #247): home/away from iPhone arrive/leave Shortcuts + home Wi-Fi; hub quiet in the room while he's out (except "I'm home"), reminders to Telegram. Also Dec 7 (#246): hub speed fixes, root cause unconfirmed.
- **Branch / PR:** claude/project-thread-affjtt
- **Next:** ziad does `hub/PHONE.md` step 5 once (Shortcuts + PHONE_IP/MAC). Speed: get phone Stats stage times or `journalctl -u jarvis-hub | grep '\[time\]'`. Earlier: re-run install_nano.sh, PC + hub both need updating for the wake claim.
- **Watch out:** 7 tests fail in the cloud container on main too (calendar/canvas/pdf deps). Gemini/Jules PRs: don't auto-merge; Claude reviews.
