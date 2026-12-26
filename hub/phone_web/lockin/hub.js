// Talks to Hikari's hub, if this app is served by it. The phone always keeps the main copy.
import { PRAYERS, addDays, dayOf, prayerTimes } from './times.js';
import { editDay, sleepMinutes } from './records.js';

const KEY = 'lock-in-hub'; // apart from the main data, so a backup never contains the token
const DAYS = 14;

// The small copy of today that the hub gets.
export function snapshot(data, now) {
  const s = data.settings, day = dayOf(now, s), log = data.days[day] ?? {};
  const times = {};
  for (let i = 0; i < DAYS; i++) {
    const d = addDays(day, i), t = prayerTimes(d, s);
    times[d] = Object.fromEntries(PRAYERS.map(p => [p, +t[p]]));
  }
  return {
    day, at: +now, paused: !!log.paused,
    logged: PRAYERS.filter(p => log.prayers?.[p]),
    goals: data.goals[data.mode].map(({ id, name, tiny, area }) => ({ id, name, tiny, area, done: !!log.goals?.[id] })),
    sleep: sleepMinutes(log.sleep),
    times,
  };
}

function changesFor(item, log, data) {
  if (item.kind === 'prayer' && PRAYERS.includes(item.name) && !log.prayers?.[item.name]) return { prayers: { ...log.prayers, [item.name]: 'prayed' } };
  if (item.kind === 'goal' && !log.goals?.[item.goal]) {
    const goal = [...data.goals[data.mode], ...data.goals.normal, ...data.goals.ramadan].find(g => g.id === item.goal);
    if (goal) return { goals: { ...log.goals, [goal.id]: { area: goal.area, how: item.how === 'tiny' ? 'tiny' : 'full' } } };
  }
  if (item.kind === 'sleep' && !log.sleep?.length && sleepMinutes([item.sleep])) return { sleep: [item.sleep] };
  return null;
}

// Adds what was said to Hikari. Something already logged by hand stays, and nothing is added twice.
export function applyWaiting(data, items, now) {
  const heard = new Set(data.heard), got = [];
  let next = data;
  for (const item of items) {
    got.push(item.id);
    if (heard.has(item.id)) continue;
    heard.add(item.id);
    const day = dayOf(new Date(item.at), data.settings), changes = changesFor(item, next.days[day] ?? {}, next);
    if (changes) try { next = editDay(next, dayOf(now, data.settings), day, changes); } catch { /* too old to change */ }
  }
  return { data: { ...next, heard: [...heard].slice(-50) }, got };
}

let app = null, running = null, leaving = null, again = false, timer, trouble = false;
export const hubState = () => ({ token: '', last: 0, refused: false, ...JSON.parse(localStorage.getItem(KEY)), trouble });
const save = change => localStorage.setItem(KEY, JSON.stringify({ ...JSON.parse(localStorage.getItem(KEY)), ...change }));

async function exchange(token) {
  let got = [];
  for (let round = 0; round < 3; round++) { // the second round tells the hub what arrived
    const r = await fetch(new URL('sync', document.baseURI), {
      method: 'POST', signal: AbortSignal.timeout(5000),
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...snapshot(app.getData(), new Date()), got }),
    });
    if (r.status === 401) return 'refused';
    const answer = r.ok ? await r.json() : null;
    if (!answer?.ok || hubState().token !== token) return 'trouble';
    if (!answer.waiting?.length) break;
    app.update(d => { const next = applyWaiting(d, answer.waiting, new Date()); got = next.got; return next.data; });
  }
  return 'ok';
}

export async function sync() {
  const { token, refused } = hubState();
  if (!app || !token || refused) return;
  if (running) { again = true; return running; }
  running = exchange(token).catch(() => 'trouble');
  const result = await running;
  running = null;
  trouble = result === 'trouble';
  if (hubState().token === token) {
    if (result === 'ok') save({ last: Date.now() });
    if (result === 'refused') { save({ refused: true }); app.toast("Hikari didn't accept the token. Check it in Settings."); }
  }
  if (again) { again = false; syncSoon(); }
}
export function syncSoon() {
  if (!app || !hubState().token) return;
  clearTimeout(timer);
  timer = setTimeout(sync, 3000);
}
export function startHub(parts) {
  app = parts;
  document.addEventListener('visibilitychange', () => { if (!document.hidden) sync(); });
  sync();
}

export async function connect(typed) {
  const token = typed.trim();
  if (!token) throw new Error('Paste the token first.');
  // A header can only hold plain characters, and a token never has spaces.
  if (!/^[\x21-\x7e]+$/.test(token)) throw new Error("That doesn't look like a token. Copy it again, without spaces.");
  await running;
  await leaving;
  save({ token, refused: false, last: 0 });
  await sync();
}
// Forgets the token here and asks the hub to delete its copy. False = the hub couldn't be reached, so it still has it.
export function disconnect() {
  const { token } = hubState(), before = running;
  localStorage.removeItem(KEY);
  trouble = false;
  leaving = (async () => {
    await before; // a copy still on its way must not arrive after this
    const r = await fetch(new URL('sync', document.baseURI), {
      method: 'POST', signal: AbortSignal.timeout(5000), keepalive: true,
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' }, body: '{"forget":true}',
    });
    return r.ok && (await r.json()).ok === true;
  })().catch(() => false);
  return leaving;
}
// Whether the page comes from Hikari's hub at all.
export const onHub = () => fetch('/ping', { signal: AbortSignal.timeout(5000) }).then(r => r.json()).then(r => r.hikari === true).catch(() => false);
