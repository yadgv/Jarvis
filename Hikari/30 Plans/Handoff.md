---
type: log
tags: [handoff, ai]
summary: "Current task baton between Claude and Gemini; read first, update when you stop"
updated: 2026-12-02
---
# Handoff

Overwrite this when you stop working. Keep it short.

- **Agent:** Claude
- **Task:** Phone app step 2 (home-screen web app), written by Gemini as a trial
- **Branch / PR:** gemini/phone-web-app, PR #181 (merged)
- **Done:** `hub/phone_web/` (index.html, manifest.json, icon.svg) served at `/` by [[hub-phone_api]]; PHONE.md "Web app" section; tests. Vault updated.
- **Next:** ziad tries it on the iPhone (`sudo tailscale serve --bg 47332`, open https://<nano>.<tailnet>.ts.net, Add to Home Screen); add a PNG apple-touch-icon; then Approve/Deny + notifications. Still open: confirm hub audio fix from PR #180.
- **Watch out:** iOS ignores SVG touch icons; Safari mic needs HTTPS.
