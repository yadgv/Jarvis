"""The Obsidian plugin "Hikari Cosmos": it loads, and its galaxy layout holds together. Needs Node; skipped without it."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent / "Hikari" / ".obsidian" / "plugins" / "hikari-cosmos"

SCRIPT = r"""
const Module = require('module'), load = Module._load;
const C = class {};
Module._load = (n, ...a) => n === 'obsidian' ? { Plugin: C, ItemView: C, PluginSettingTab: C, Setting: C, FuzzySuggestModal: C } : load(n, ...a);
const { buildCosmos, planetPos } = require(process.argv[1]).testing;
const notes = [{ path: 'Home.md', name: 'Home', links: ['Code/Hub/h0.md', 'gone.md', 'Home.md'] }];
for (let i = 0; i < 90; i++) notes.push({ path: `Code/Hub/h${i}.md`, name: 'h' + i, links: ['Home.md'] });
for (let i = 0; i < 12; i++) notes.push({ path: `Code/Brain/b${i}.md`, name: 'b' + i, links: [] });
for (let i = 0; i < 5; i++) notes.push({ path: `30 Plans/p${i}.md`, name: 'p' + i, links: [] });
const c = buildCosmos(notes), empty = buildCosmos([]);
const far = c.planets.every((p) => { const s = c.systems[p.sys], q = planetPos(p, s, 1234, [0, 0, 0]); return Math.hypot(q[0] - s.x, q[2] - s.z) <= s.radius && q.every(Number.isFinite); });
let gap = 1e9;
c.systems.forEach((a, i) => c.systems.forEach((b, j) => { if (j > i) gap = Math.min(gap, Math.hypot(a.x - b.x, a.z - b.z) - a.radius - b.radius); }));
console.log(JSON.stringify({ systems: c.systems.map((s) => [s.key, s.name, s.count]), links: c.links.length, planets: c.planets.length, far, gap, empty: empty.systems.length, same: JSON.stringify(c) === JSON.stringify(buildCosmos(notes)) }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_galaxy_layout():
    out = subprocess.run(["node", "-e", SCRIPT, str(PLUGIN / "main.js")], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert sorted(got["systems"]) == [["", "Core", 1], ["30 Plans", "Plans", 5], ["Code/Brain", "Brain", 12], ["Code/Hub", "Hub", 90]]
    assert got["planets"] == 108
    assert got["links"] == 90  # two-way links once, no self links, no missing notes
    assert got["far"]  # planets stay inside their system
    assert got["gap"] > 0  # systems never overlap
    assert got["empty"] == 1 and got["same"]


def test_plugin_is_enabled_and_matches_its_folder():
    assert json.loads((PLUGIN / "manifest.json").read_text())["id"] == PLUGIN.name
    assert PLUGIN.name in json.loads((PLUGIN.parent.parent / "community-plugins.json").read_text())
