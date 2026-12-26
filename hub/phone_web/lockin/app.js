import { h, button, toast, icon } from './ui.js';
import { dayOf } from './times.js';
import { newData, editDay, toBackup, fromBackup } from './records.js';
import { finishedOn, sessionState } from './focus.js';
import { startHub, syncSoon } from './hub.js';
import { setup } from './screens/setup.js';
import { today as todayScreen } from './screens/today.js';
import { checkin, review } from './screens/checkin.js';
import { month } from './screens/month.js';
import { missed } from './screens/missed.js';
import { settings } from './screens/settings.js';

const KEY = 'lock-in';
const app = document.getElementById('app'), nav = document.getElementById('nav');
const SCREENS = { today: todayScreen, checkin, review, month, missed, settings };
const TABS = [
  ['today', 'Today', '<path d="M3 17h18M6.5 17a5.5 5.5 0 0 1 11 0M12 4v3M4.5 8.5l2 2M19.5 8.5l-2 2"/>'],
  ['checkin', 'Check-in', '<path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5Z"/>'],
  ['month', 'Month', '<rect x="4" y="5" width="16" height="15" rx="3"/><path d="M4 10h16M8 3v4M16 3v4"/>'],
  ['settings', 'Settings', '<path d="M4 8h9M19 8h1M4 16h1M11 16h9"/><circle cx="16" cy="8" r="2.5"/><circle cx="8" cy="16" r="2.5"/>'],
];
const UNDER = { review: 'checkin', missed: 'month' };
let data = null, at = 'today', extra;

// --- Data ---
export const getData = () => data;
export const today = () => dayOf(new Date(), data.settings);
export const goalsNow = (d = data) => d.goals[d.mode];

// Reads the newest saved data, changes it, saves it and draws the screen again.
export function update(change, quiet) {
  const next = change(JSON.parse(localStorage.getItem(KEY)) ?? data);
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { throw new Error("Couldn't save. Your phone may be out of space."); }
  data = next;
  syncSoon();
  if (!quiet) draw();
}
// Things that happen by themselves must not redraw a form someone is typing in.
const drawUnlessTyping = () => { if (!app.querySelector('form')) draw(); };
// Changes one day: change gets what is logged for it and returns the parts that are different.
export const updateDay = (day, change) => update(d => editDay(d, today(), day, change(d.days[day] ?? {})));

// Logs a focus block that ended, even if the app was closed at the time.
function settle() {
  const now = Date.now(), s = data.session;
  if (!s) return;
  const day = finishedOn(s, now, data.settings), goal = [...goalsNow(), ...data.goals.normal, ...data.goals.ramadan].find(g => g.id === s.goalId);
  const same = d => d.session?.workEnds === s.workEnds; // it may have been stopped in another window
  if (day) update(d => {
    if (!same(d)) return d;
    const done = { ...d, session: { ...s, saved: true } };
    if (!goal) return done;
    try { return editDay(done, today(), day, { goals: { ...d.days[day]?.goals, [goal.id]: { area: goal.area, how: 'full' } } }); } catch { return done; }
  }, true);
  if (data.session?.saved && sessionState(s, now).phase === 'over') update(d => (same(d) ? { ...d, session: null } : d), true);
  else if (!day) return;
  drawUnlessTyping();
}

// --- Screens ---
export function go(screen, param) {
  at = screen; extra = param;
  draw();
  scrollTo(0, 0);
}
export function draw() {
  app.replaceChildren(...[SCREENS[at](extra)].flat(Infinity).filter(Boolean));
  nav.hidden = false;
  const tab = TABS.findIndex(([id]) => id === (UNDER[at] ?? at));
  nav.style.setProperty('--at', tab);
  nav.querySelectorAll('button').forEach((b, i) => (i === tab ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current')));
}
nav.append(h('div', { class: 'lens' }), ...TABS.map(([id, name, paths]) => h('button', { type: 'button', onclick: () => go(id) }, icon(paths), name)));

function begin() {
  try { draw(); } catch { return damaged(localStorage.getItem(KEY)); }
  setInterval(tick, 1000);
  tick();
  startHub({ getData, toast, update: change => { update(change, true); drawUnlessTyping(); } });
}
let minute, failed;
function tick() {
  try { settle(); failed = false; } catch (e) { if (!failed) toast(e.message); failed = true; }
  document.dispatchEvent(new Event('second'));
  const m = Math.floor(Date.now() / 60000);
  if (m !== minute && at === 'today' && !app.querySelector('form')) draw();
  minute = m;
}
document.addEventListener('visibilitychange', () => { if (!document.hidden && data) tick(); });
// Another open window changed something.
addEventListener('storage', e => { if (e.key === KEY && e.newValue && data) { data = JSON.parse(e.newValue); drawUnlessTyping(); } });

export async function saveFile(text, name) {
  const file = new File([text], name, { type: 'application/json' });
  if (matchMedia('(pointer: coarse)').matches && navigator.canShare?.({ files: [file] })) {
    try { await navigator.share({ files: [file] }); return true; } catch (e) { if (e.name === 'AbortError') return false; }
  }
  const url = URL.createObjectURL(file);
  h('a', { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
  return true;
}
export async function saveBackup() {
  const day = today();
  if (await saveFile(toBackup({ ...data, lastBackup: day }), `lock-in-${day}.json`)) { update(d => ({ ...d, lastBackup: day }), at === 'review'); toast('Backup saved'); }
}
// A button that opens a backup file. Nothing changes until the file is checked and the person says yes.
export function restoreButton() {
  const input = h('input', { type: 'file', hidden: true, onchange: async () => {
    const file = input.files[0];
    input.value = '';
    if (!file) return;
    try {
      const text = await file.text(), restored = fromBackup(text), savedAt = JSON.parse(text).savedAt;
      if (!confirm(`Replace everything in the app with this backup from ${new Date(savedAt).toLocaleDateString()}?`)) return;
      localStorage.setItem(KEY, JSON.stringify(restored));
      location.reload();
    } catch (e) { toast(e.message); }
  } });
  return [input, button('Load a backup', () => input.click())];
}

// --- Start ---
function install() {
  const start = () => app.replaceChildren(setup(finish));
  app.replaceChildren(h('h1', {}, 'Add Lock in to your home screen first'),
    h('p', {}, 'It opens like an app and works without internet. On iPhone, anything you set up in the browser stays in the browser, so do this before you start.'),
    h('h2', {}, 'iPhone'), h('p', {}, 'In Safari, tap Share, then Add to Home Screen.'),
    h('h2', {}, 'Android'), h('p', {}, 'In Chrome, open the menu, then tap Add to Home screen.'),
    h('p', {}, 'Then open Lock in from your home screen.'),
    button('Use it in the browser anyway', start, { class: 'link' }), h('div', { class: 'buttons' }, restoreButton()));
}
function finish({ settings, goals }) {
  if (localStorage.getItem(KEY)) return location.reload(); // already set up in another window
  data = newData(dayOf(new Date(), settings), settings, goals);
  localStorage.setItem(KEY, JSON.stringify(data));
  navigator.storage?.persist?.();
  begin();
  scrollTo(0, 0);
}
function damaged(raw) {
  nav.hidden = true;
  app.replaceChildren(h('h1', {}, "Your saved data can't be read"),
    h('p', {}, 'Nothing has been deleted. Save the damaged data first, then load your last backup.'),
    h('div', { class: 'buttons' }, button('Save the damaged data', () => saveFile(raw, 'lock-in-damaged.txt')), restoreButton()));
}
const raw = localStorage.getItem(KEY);
if (raw === null) {
  const installed = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  installed ? app.replaceChildren(setup(finish)) : install();
} else {
  try { data = fromBackup(`{"app":"lock-in","data":${raw}}`); } catch { damaged(raw); }
  if (data) begin();
}
navigator.serviceWorker?.register('sw.js').catch(() => {});
