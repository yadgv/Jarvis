import { h, button, form, field, drawing, icon, clock, niceDay, toast } from '../ui.js';
import { PRAYERS, prayerTimes, nextPrayer, addDays, hijri, placeIsOld } from '../times.js';
import { reviewDue, sleepMinutes } from '../records.js';
import { startSession, sessionState } from '../focus.js';
import { getData, update, updateDay, go, draw, today as currentDay, goalsNow } from '../app.js';

export const AREAS = { deen: 'Deen', body: 'Body', work: 'Work', phone: 'Phone' };
export const PRAYER_NAMES = { fajr: 'Fajr', dhuhr: 'Dhuhr', asr: 'Asr', maghrib: 'Maghrib', isha: 'Isha' };
const MONTHS = ['Muharram', 'Safar', 'Rabi al-Awwal', 'Rabi al-Thani', 'Jumada al-Ula', 'Jumada al-Akhirah', 'Rajab', 'Shaban', 'Ramadan', 'Shawwal', 'Dhul Qadah', 'Dhul Hijjah'];
const CHECK = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.5l3.2 3L13 4.5"/></svg>';
let tiny = false, sleepOpen = null; // sleepOpen holds the times while they are being typed

const span = ms => { const m = Math.max(1, Math.ceil(ms / 60000)); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`; };
const tick = (on, name, words, action) => h('button', { type: 'button', class: 'tick', 'aria-pressed': String(on), 'aria-label': name, onclick: () => { try { action(); } catch (e) { toast(e.message); } } }, words, h('i', {}, drawing(CHECK)));

// The day as the sun's path, with each prayer where the sun is at its time.
function arc(times, prayed, next, now) {
  const from = +times.fajr - 35 * 60000, to = +times.isha + 35 * 60000;
  const x = t => 14 + 322 * (t - from) / (to - from);
  const height = t => Math.cos(Math.max(-1, Math.min(1, (t - times.dhuhr) / 43200000)) * Math.PI);
  const horizon = height(+times.maghrib), low = Math.min(height(from), height(to));
  const scale = Math.min(54 / Math.max(1 - horizon, .01), 34 / Math.max(horizon - low, .01));
  const y = t => 66 - (height(t) - horizon) * scale;
  const points = Array.from({ length: 61 }, (_, i) => from + (to - from) * i / 60).map(t => `${x(t).toFixed(1)} ${y(t).toFixed(1)}`);
  const marks = PRAYERS.map(p => `<circle class="mark ${prayed[p] === 'prayed' ? 'prayed' : ''} ${p === next ? 'upcoming' : ''}" cx="${x(+times[p])}" cy="${y(+times[p])}" r="${p === next ? 7 : 5}"/>`).join('');
  const sun = now > from && now < to ? `<circle class="sun" cx="${x(now)}" cy="${y(now)}" r="8"/>` : '';
  return drawing(`<svg class="arc" viewBox="0 0 350 112" aria-hidden="true"><path class="horizon" d="M0 66H350"/><path class="path" d="M${points.join('L')}"/>${marks}${sun}</svg>`);
}

function notices(d, day, now, times) {
  const s = d.settings, date = hijri(day, s.hijriShift), out = [];
  const note = (text, ...buttons) => out.push(h('div', { class: 'note' }, h('p', {}, text), h('div', { class: 'buttons' }, buttons)));
  if (placeIsOld(s, Intl.DateTimeFormat().resolvedOptions().timeZone)) note("You're in a new time zone. Update your location for correct prayer times.", button('Update location', () => go('settings', 'place')));
  if (d.mode === 'normal' && date.month === 9 && d.ramadanAnswered !== date.year) note('Ramadan has started. Switch to Ramadan mode? It has its own goals, and your workout moves to after Maghrib.',
    button('Switch', () => { update(o => ({ ...o, mode: 'ramadan', goals: { ...o.goals, ramadan: o.goals.ramadan.length ? o.goals.ramadan : o.goals.normal } })); go('settings', 'goals'); }, { class: 'main' }),
    button('No', () => update(o => ({ ...o, ramadanAnswered: date.year }))));
  if (d.mode === 'ramadan' && date.month > 9) note('Ramadan is over. Go back to your normal goals?', button('Go back', () => update(o => ({ ...o, mode: 'normal' })), { class: 'main' }));
  const plan = d.days[addDays(day, -1)]?.checkin?.tomorrow;
  if (plan) out.push(h('div', { class: 'note' }, h('p', {}, h('small', {}, 'Your one thing for today')), h('p', {}, plan)));
  if (reviewDue(d, day)) note('Your weekly review is ready.', button('Start the review', () => go('review')));
  if (now >= times.isha && !d.days[day]?.checkin) note('Time for your night check-in.', button('Start the check-in', () => go('checkin')));
  return out;
}

function timer(d, goal) {
  const left = h('p', { class: 'timer', role: 'timer' }), words = h('p', { class: 'quiet' });
  const show = () => {
    const now = sessionState(d.session, Date.now()), sec = Math.ceil(now.left / 1000);
    left.textContent = `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`;
    words.textContent = now.phase === 'work' ? goal.name : 'Block done. Take your break.';
  };
  show();
  const each = () => (left.isConnected ? show() : document.removeEventListener('second', each));
  document.addEventListener('second', each);
  return h('div', { class: 'note' }, left, words, button(d.session.saved ? 'End the break' : 'Stop early', () => update(o => ({ ...o, session: null }))));
}

function goalRow(d, day, log, goal, isToday, times) {
  const done = log.goals?.[goal.id];
  const set = how => updateDay(day, l => { const { [goal.id]: old, ...rest } = l.goals ?? {}; return { goals: how && !old ? { ...rest, [goal.id]: { area: goal.area, how } } : rest }; });
  const name = (done ? done.how === 'tiny' : tiny) ? goal.tiny : goal.name;
  let control;
  if (done || tiny) control = tick(!!done, name, done ? 'Done' : 'Not done', () => set('tiny'));
  else if (goal.area === 'phone') control = button(isToday ? 'Answer tonight' : 'Answer', () => go('checkin', day), { class: 'link' });
  else if (goal.timer && isToday) control = d.session ? null : button('Start', () => update(o => ({ ...o, session: startSession(goal.id, o.settings.focus, Date.now()) })), { 'aria-label': `Start ${goal.name}` });
  else control = tick(false, name, 'Not done', () => set('full'));
  return [h('div', { class: 'row' }, h('div', {}, h('strong', {}, name), d.mode === 'ramadan' && goal.area === 'body' ? h('small', {}, `After Maghrib, ${clock(times.maghrib)}`) : null), control),
    isToday && d.session?.goalId === goal.id ? timer(d, goal) : null];
}

function deenExtra(day, log, isToday, now, times) {
  const due = isToday ? (now < times.dhuhr ? ['morning'] : now >= times.asr ? ['evening'] : []) : ['morning', 'evening'];
  return [due.map(k => h('div', { class: 'row' }, h('strong', {}, k === 'morning' ? 'Morning adhkar' : 'Evening adhkar'),
      tick(!!log.adhkar?.[k], `${k} adhkar`, log.adhkar?.[k] ? 'Done' : 'Not done', () => updateDay(day, l => { const { [k]: old, ...rest } = l.adhkar ?? {}; return { adhkar: old ? rest : { ...rest, [k]: true } }; })))),
    h('div', { class: 'extra' }, h('a', { href: 'https://quran.com', target: '_blank', rel: 'noopener' }, 'Open Quran'), h('a', { href: 'https://sunnah.com/hisn', target: '_blank', rel: 'noopener' }, 'Open adhkar'))];
}

function sleep(day, log) {
  const slept = log.sleep ?? [], total = sleepMinutes(slept);
  if (!sleepOpen) return h('div', { class: 'extra' }, button(total ? `Slept ${Math.floor(total / 60)} h ${total % 60} min` : 'Log sleep', () => { sleepOpen = { a: slept[0]?.[0], b: slept[0]?.[1], c: slept[1]?.[0], d: slept[1]?.[1] }; draw(); }, { class: 'link' }));
  const time = (label, name) => field(label, { type: 'time', name, value: sleepOpen[name] ?? '', oninput: e => { sleepOpen[name] = e.target.value; } });
  return [form([h('div', { class: 'pair' }, time('Fell asleep', 'a'), time('Woke up', 'b')),
    h('p', { class: 'quiet' }, 'If you slept again after Fajr:'),
    h('div', { class: 'pair' }, time('Fell asleep', 'c'), time('Woke up', 'd'))], 'Save sleep', v => {
    const pairs = [[v.a, v.b], [v.c, v.d]];
    if (pairs.some(([x, y]) => !x !== !y)) throw new Error('Fill in both times, or leave both empty.');
    sleepOpen = null;
    updateDay(day, () => ({ sleep: pairs.filter(([x]) => x) }));
  }), button('Cancel', () => { sleepOpen = null; draw(); }, { class: 'link' })];
}

export function today(asked) {
  const d = getData(), now = new Date(), current = currentDay(), week = addDays(current, -7), first = week > d.startedOn ? week : d.startedOn;
  const day = asked && asked < current && asked >= first ? asked : current, isToday = day === current;
  const log = d.days[day] ?? {}, times = prayerTimes(day, d.settings), next = nextPrayer(now, d.settings), date = hijri(day, d.settings.hijriShift);
  const upcoming = isToday && +next.at === +times[next.name] ? next.name : null;
  const move = (to, name, path, ok) => h('button', { type: 'button', 'aria-label': name, disabled: !ok, onclick: () => { sleepOpen = null; go('today', to); } }, icon(path));
  const CYCLE = { undefined: 'prayed', prayed: 'missed', missed: undefined };

  return [
    h('section', { class: 'sky' },
      h('header', {}, move(addDays(day, -1), 'Day before', '<path d="M15 5l-7 7 7 7"/>', day > first),
        h('div', {}, h('h1', {}, niceDay(day)), h('small', {}, `${date.day} ${MONTHS[date.month - 1]} ${date.year}`)),
        move(addDays(day, 1), 'Day after', '<path d="M9 5l7 7-7 7"/>', !isToday)),
      h('p', { class: 'next' }, isToday ? `${PRAYER_NAMES[next.name]} in ${span(next.at - now)}` : 'Looking back'),
      arc(times, log.prayers ?? {}, upcoming, isToday ? +now : 0),
      h('div', { class: 'prayers' }, PRAYERS.map(p => {
        const state = log.prayers?.[p];
        return h('button', { type: 'button', 'data-state': state, 'data-next': String(p === upcoming), 'aria-label': `${PRAYER_NAMES[p]}, ${clock(times[p])}, ${state ?? 'not marked'}`,
          onclick: () => { try { updateDay(day, l => { const { [p]: old, ...rest } = l.prayers ?? {}; const to = CYCLE[old]; return { prayers: to ? { ...rest, [p]: to } : rest }; }); } catch (e) { toast(e.message); } } },
          PRAYER_NAMES[p], h('span', {}, clock(times[p])), h('b', {}, state === 'prayed' ? 'Prayed' : state === 'missed' ? 'Missed' : p === upcoming ? 'Next' : '\u00a0'));
      }))),
    log.paused ? h('div', { class: 'note' }, h('p', {}, 'This day is paused. It is left out of your counts.'), button('Unpause', () => updateDay(day, () => ({ paused: undefined })))) : null,
    isToday ? notices(d, day, now, times) : null,
    Object.entries(AREAS).map(([area, name]) => h('section', { class: 'area' }, h('h2', {}, name),
      goalsNow().filter(g => g.area === area).map(g => goalRow(d, day, log, g, isToday, times)),
      area === 'deen' ? deenExtra(day, log, isToday, now, times) : area === 'body' ? sleep(day, log) : null)),
    button(tiny ? 'Show full versions' : 'Bad day? Show tiny versions', () => { tiny = !tiny; draw(); }, { class: 'wide' }),
  ];
}
