// Passes the page in front to Hikari (http://127.0.0.1:47321) and answers his
// requests for the page's code. Nothing is sent anywhere else.
const HIKARI = "http://127.0.0.1:47321";

// The toolbar icon shows ON (green) while Hikari is reachable, OFF (grey) when not.
let shown = null;
function badge(on) {
  if (on === shown) return;
  shown = on;
  chrome.action.setBadgeText({text: on ? "ON" : "OFF"});
  chrome.action.setBadgeBackgroundColor({color: on ? "#1a9e4b" : "#777777"});
  chrome.action.setTitle({title: on ? "Hikari eyes: connected to Hikari"
                                    : "Hikari eyes: can't reach Hikari (is Hikari running?)"});
}

async function post(path, body) {
  try {
    const r = await fetch(HIKARI + path, {method: "POST", headers: {"Content-Type": "application/json"},
                                          body: JSON.stringify(body)});
    badge(r.ok);
    return r.ok ? await r.json() : {};
  } catch (e) { badge(false); return {}; }   // Hikari isn't running
}

async function activeTab() {
  const [tab] = await chrome.tabs.query({active: true, lastFocusedWindow: true});
  return tab;
}

async function sendHtml() {
  const tab = await activeTab();
  if (!tab) return;
  try {
    const res = await chrome.tabs.sendMessage(tab.id, {kind: "html"});
    if (res) await post("/html", res);
  } catch (e) {
    // No content script there (a new tab or a browser page): read it directly.
    try {
      const [r] = await chrome.scripting.executeScript({target: {tabId: tab.id},
        func: () => ({url: location.href, html: document.documentElement.outerHTML})});
      if (r && r.result) await post("/html", r.result);
    } catch (e2) { await post("/html", {url: tab.url || "", html: ""}); }
  }
}

async function sendFind(query) {
  const tab = await activeTab();
  let res = {found: false};
  try { if (tab) res = await chrome.tabs.sendMessage(tab.id, {kind: "find", query}) || res; } catch (e) { /* no content script */ }
  await post("/found", res);
}

// "Loop the video", "skip 30 seconds", "play it at 1.5x": runs in the page (every frame, so embedded
// players work too). Picks the playing video, else the biggest one on screen.
function videoCmd(cmd) {
  const vids = Array.from(document.querySelectorAll("video")).filter(v => v.readyState > 0 || v.src || v.currentSrc);
  if (!vids.length) return {ok: false, error: "no video"};
  const area = v => { const r = v.getBoundingClientRect(); return r.width * r.height; };
  const v = vids.find(x => !x.paused && !x.ended) || vids.sort((a, b) => area(b) - area(a))[0];
  const n = Number(cmd.value);
  switch (cmd.action) {
    case "loop_on": v.loop = true; break;
    case "loop_off": v.loop = false; break;
    case "loop_toggle": v.loop = !v.loop; break;
    case "pause": v.pause(); break;
    case "play": v.play().catch(() => {}); break;
    case "restart": v.currentTime = 0; v.play().catch(() => {}); break;
    case "seek": if (isFinite(n)) v.currentTime = Math.max(0, n); break;
    case "skip": if (isFinite(n)) v.currentTime = Math.max(0, v.currentTime + n); break;
    case "speed": if (isFinite(n) && n > 0) v.playbackRate = Math.min(4, Math.max(0.25, n)); break;
    default: break;   // "status"
  }
  return {ok: true, playing: !v.paused, loop: v.loop, time: v.currentTime, duration: isFinite(v.duration) ? v.duration : 0,
          rate: v.playbackRate, title: document.title, url: location.href, top: window === window.top};
}

async function sendVideo(raw) {
  let cmd = {};
  try { cmd = JSON.parse(raw); } catch (e) { /* bad command */ }
  // The tab in front first, then any tab playing sound (music in the background).
  const front = await activeTab();
  const audible = await chrome.tabs.query({audible: true});
  const tabs = [front, ...audible].filter((t, i, all) => t && all.findIndex(x => x && x.id === t.id) === i);
  let res = {ok: false, error: "no video"};
  for (const tab of tabs) {
    try {
      const out = await chrome.scripting.executeScript({target: {tabId: tab.id, allFrames: true}, func: videoCmd, args: [cmd]});
      const hits = out.map(r => r.result).filter(r => r && r.ok);
      if (hits.length) { res = hits.find(r => r.playing) || hits[0]; break; }
    } catch (e) { /* a browser page: no scripts allowed */ }
  }
  await post("/video", res);
}

async function handle(want) {
  if (want === "html") await sendHtml();
  if (want && want.startsWith("find:")) await sendFind(want.slice(5));
  if (want && want.startsWith("video:")) await sendVideo(want.slice(6));
}

chrome.runtime.onMessage.addListener((msg, sender) => {
  if (msg.kind !== "page" || !sender.tab || !sender.tab.active) return;
  post("/page", msg.page).then(r => r && handle(r.want));
});

// Switching tabs or windows: ask the new tab to report itself.
async function poke() {
  const tab = await activeTab();
  if (tab) chrome.tabs.sendMessage(tab.id, {kind: "report"}).catch(() => {});
}
chrome.tabs.onActivated.addListener(poke);
chrome.windows.onFocusChanged.addListener(poke);

// Wait for Hikari's requests ("show me the code of this page"). The alarm
// wakes this worker if the browser put it to sleep.
let waiting = false;
async function listen() {
  if (waiting) return;
  waiting = true;
  try {
    for (let i = 0; i < 6; i++) {
      const r = await fetch(HIKARI + "/next", {method: "POST", headers: {"Content-Type": "application/json"},
                                               body: "{}"});
      badge(r.ok);
      if (!r.ok) break;
      const j = await r.json();
      if (j.want) await handle(j.want);
    }
  } catch (e) { badge(false); /* Hikari isn't running */ }
  waiting = false;
}
chrome.alarms.create("jarvis", {periodInMinutes: 0.5});
chrome.alarms.onAlarm.addListener(() => { listen(); poke(); });
chrome.runtime.onStartup.addListener(listen);
chrome.runtime.onInstalled.addListener(listen);
listen();
