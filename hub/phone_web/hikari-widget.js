// Hikari Home Screen widget for the free Scriptable app (iPhone).
// Setup: install Scriptable, new script, paste this, set HUB and TOKEN below, run once.
// Then long-press the Home Screen > + > Scriptable > pick this script. Tap the widget to open the Hikari app.
// Widget parameter (optional): a scene name, e.g. "movie": tapping then runs that scene instead.
const HUB = "https://YOUR-NANO.tailnet.ts.net";   // the same address as the Hikari web app
const TOKEN = "PASTE-PHONE-TOKEN";                // hub log or keys.env PHONE_TOKEN

async function get(path) {
  const r = new Request(HUB + path);
  r.headers = { Authorization: "Bearer " + TOKEN };
  r.timeoutInterval = 10;
  return await r.loadJSON();
}

const scene = (args.widgetParameter || "").trim();
if (args.queryParameters && args.queryParameters.scene) {   // opened from the widget with a scene
  const r = new Request(HUB + "/scenes");
  r.method = "POST";
  r.headers = { Authorization: "Bearer " + TOKEN, "Content-Type": "application/json" };
  r.body = JSON.stringify({ run: args.queryParameters.scene });
  const j = await r.loadJSON();
  const a = new Alert(); a.title = "Hikari"; a.message = j.reply || j.error || "done"; a.addAction("OK"); await a.present();
  Script.complete(); return;
}

const w = new ListWidget();
w.backgroundColor = new Color("#0b0b0d");
w.url = scene ? "scriptable:///run/" + encodeURIComponent(Script.name()) + "?scene=" + encodeURIComponent(scene) : HUB + "/";
w.refreshAfterDate = new Date(Date.now() + 15 * 60 * 1000);
function line(t, size, colour) {
  const x = w.addText(t); x.font = Font.mediumMonospacedSystemFont(size); x.textColor = new Color(colour || "#e8e6ee");
  x.lineLimit = 2; return x;
}
try {
  const d = await get("/widget");
  line("HIKARI" + (scene ? " · " + scene : ""), 10, "#9b8ac4");
  w.addSpacer(4);
  line(d.headline || "All quiet", 13);
  w.addSpacer(4);
  if (d.you) line("you  " + d.you + (d.you_for ? " " + d.you_for : ""), 10, "#a09cab");
  line("pc   " + (d.pc ? "on" : "off") + (d.hub_temp != null ? "   hub " + Math.round(d.hub_temp) + "°" : ""), 10, "#a09cab");
  if (d.playing) line("♪ " + d.playing, 10, "#a09cab");
} catch (e) {
  line("HIKARI", 10, "#9b8ac4"); line("hub unreachable", 12, "#d98080");
}
if (config.runsInWidget) Script.setWidget(w); else await w.presentSmall();
Script.complete();
