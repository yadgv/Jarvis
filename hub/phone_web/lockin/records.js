import { addDays } from './times.js';

const AREAS = new Set(['body', 'work', 'phone']);
const BACKUP_ERR = "That isn't a Lock-in backup. Nothing was changed.";

const isObj = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const isDay = v => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v);

export function newData(startedOn, settings = {}, goals = []) {
  return {
    v: 1,
    startedOn,
    settings: {
      reviewDay: 5,
      ...settings,
      focus: { work: 25, rest: 5, ...settings?.focus },
    },
    mode: 'normal',
    ramadanAnswered: null,
    goals: { normal: [...goals], ramadan: [] },
    days: {},
    missed: [],
    reviews: {},
    session: null,
    lastBackup: null,
  };
}

export function editDay(data, today, day, changes) {
  let editable = false;
  for (let i = 0; i <= 7; i++) {
    if (addDays(today, -i) === day) {
      editable = true;
      break;
    }
  }
  if (day < data.startedOn) throw new Error('This is before your first day in the app.');
  if (!editable) throw new Error('Only today and the last 7 days can be edited.');

  const nextDay = { ...(data.days[day] || {}), ...changes };
  for (const key of Object.keys(changes)) {
    if (changes[key] === undefined) delete nextDay[key];
  }

  return {
    ...data,
    days: { ...data.days, [day]: nextDay },
  };
}

export function count(data, area, today) {
  if (!AREAS.has(area)) throw new Error(`Area "${area}" has no count.`);

  const first = addDays(today, -29);
  const from = first > data.startedOn ? first : data.startedOn;
  let done = 0;
  let of = 0;

  for (let day = from; day <= today; day = addDays(day, 1)) {
    const entry = data.days[day];
    if (entry?.paused) continue;
    const hit = Object.values(entry?.goals || {}).some(
      g => g?.area === area && (g.how === 'full' || g.how === 'tiny')
    );
    // Today only enters the count once this area has a logged action.
    if (day === today && !hit) continue;
    of++;
    if (hit) done++;
  }

  return { done, of };
}

function parseMinutes(hhmm) {
  if (typeof hhmm !== 'string') return null;
  const match = /^(\d{1,2}):(\d{2})$/.exec(hhmm.trim());
  if (!match) return null;
  const hours = Number(match[1]);
  const mins = Number(match[2]);
  if (hours > 23 || mins > 59) return null;
  return hours * 60 + mins;
}

export function sleepMinutes(sleep) {
  if (!Array.isArray(sleep)) return 0;
  let total = 0;
  for (const stretch of sleep) {
    if (!Array.isArray(stretch) || stretch.length < 2) continue;
    const start = parseMinutes(stretch[0]);
    const end = parseMinutes(stretch[1]);
    if (start === null || end === null) continue;
    let diff = end - start;
    if (diff < 0) diff += 1440;
    total += diff;
  }
  return total;
}

export function toBackup(data) {
  return JSON.stringify({
    app: 'lock-in',
    savedAt: new Date().toISOString(),
    data,
  });
}

export function fromBackup(text) {
  let parsed;
  try {
    parsed = JSON.parse(text);
  } catch {
    throw new Error(BACKUP_ERR);
  }

  const d = parsed?.data;
  const valid =
    isObj(parsed) &&
    parsed.app === 'lock-in' &&
    isObj(d) &&
    d.v === 1 &&
    isDay(d.startedOn) &&
    isObj(d.settings) &&
    isObj(d.settings.place) &&
    Number.isFinite(d.settings.place.lat) &&
    Number.isFinite(d.settings.place.lon) &&
    typeof d.settings.method === 'string' &&
    (d.mode === 'normal' || d.mode === 'ramadan') &&
    (d.ramadanAnswered === null || (typeof d.ramadanAnswered === 'number' && Number.isFinite(d.ramadanAnswered))) &&
    isObj(d.goals) &&
    Array.isArray(d.goals.normal) &&
    Array.isArray(d.goals.ramadan) &&
    isObj(d.days) &&
    Array.isArray(d.missed) &&
    isObj(d.reviews) &&
    (d.session === null || isObj(d.session)) &&
    (d.lastBackup === null || isDay(d.lastBackup));

  if (!valid) throw new Error(BACKUP_ERR);
  return d;
}

// The weekly review is due from the review day until it is done, but not in the first days.
export function reviewDue(data, today) {
  const back = (new Date(today + 'T12:00Z').getUTCDay() - data.settings.reviewDay + 7) % 7;
  const due = addDays(today, -back);
  return due > data.startedOn && !Object.keys(data.reviews).some(day => day >= due);
}
