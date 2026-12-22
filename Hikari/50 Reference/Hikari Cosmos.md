---
type: reference
tags: [reference, obsidian]
summary: "Our own Obsidian plugin: the vault as a galaxy, plus a space look for the whole app"
updated: 2026-12-22
---
# Hikari Cosmos

Code: `Hikari/.obsidian/plugins/hikari-cosmos/` (`main.js`, `styles.css`; no build step). Test: `tests/test_cosmos_plugin.py`. His settings are in `data.json` there (git-ignored).

## Use
- Open: **✦ Cosmos** in the status bar, or command palette > "Open the galaxy".
- Drag = turn, wheel = zoom to the cursor, right-drag = move, Esc or double-click empty space = whole galaxy, `/` = fly to a note.
- Click a system to fly in; click a planet to open the note beside it (Ctrl+click = new tab).
- Styles: Galaxy, HUD, Real; buttons at the top of the galaxy, or the "Next style" command.
- Settings > Hikari Cosmos: panel darkness, backdrop brightness, glow, quality, open at startup.

## What things mean
- Folder = solar system (`Code/` is split by subfolder). Note = planet. Root notes circle the black hole.
- Point at a planet: the notes linked to it glow. Link lines are off (ziad, Dec 22: no lines across the planets); Settings > Link lines turns them on.
- Bigger planet = more links and opened more often. Rings = the most linked. Glow = `updated` in the last 7 days.

## How it works
- Raw WebGL2, no libraries, no network; never writes to notes. Written from scratch (Rho Network's licence is PolyForm Strict, so none of its code is used).
- `buildCosmos` = layout (tested); `SH` = shaders; `Engine` = galaxy; `CosmosView` = tab, camera, labels; `Backdrop` = stars behind the app; `body.cosmos` CSS = glass panels, dark mode only.
- Quality "Auto" lowers the resolution when frames are slow. The backdrop runs at 30 fps and pauses when Obsidian isn't focused.
