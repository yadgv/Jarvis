import { h, button, niceDay } from '../ui.js';
import { PRAYERS, addDays, islamicDates } from '../times.js';
import { count } from '../records.js';
import { getData, go, today as currentDay, goalsNow } from '../app.js';
import { AREAS, PRAYER_NAMES } from './today.js';

export function month() {
  const d = getData(), current = currentDay();
  const first = addDays(current, -29), from = first > d.startedOn ? first : d.startedOn;
  const otherGoals = d.mode === 'normal' ? d.goals.ramadan : d.goals.normal;
  const findGoal = id => goalsNow(d).find(g => g.id === id) ?? otherGoals.find(g => g.id === id);

  const history = [];
  for (let day = current; day >= from; day = addDays(day, -1)) {
    const log = d.days[day];
    if (!log) continue;

    const prayers = PRAYERS.filter(p => log.prayers?.[p] === 'prayed' || log.prayers?.[p] === 'missed');
    const deenGoals = Object.entries(log.goals ?? {}).flatMap(([id, entry]) => {
      if (entry?.area !== 'deen' || (entry.how !== 'full' && entry.how !== 'tiny')) return [];
      const goal = findGoal(id);
      if (!goal) return [];
      return [entry.how === 'tiny' ? `${goal.name} (tiny)` : goal.name];
    });
    const adhkar = ['morning', 'evening']
      .filter(k => log.adhkar?.[k])
      .map(k => (k === 'morning' ? 'Morning adhkar' : 'Evening adhkar'));
    const notes = [
      ['What went well', log.checkin?.well],
      ['What slipped', log.checkin?.slipped],
      ['One thing for tomorrow', log.checkin?.tomorrow],
    ].filter(([, text]) => text);

    if (!prayers.length && !deenGoals.length && !adhkar.length && !notes.length) continue;

    history.push(h('details', {},
      h('summary', {}, niceDay(day)),
      prayers.length ? h('p', {}, prayers.map(p => `${PRAYER_NAMES[p]}: ${log.prayers[p]}`).join(', ')) : null,
      deenGoals.length || adhkar.length ? h('ul', {}, [...deenGoals, ...adhkar].map(item => h('li', {}, item))) : null,
      notes.length ? h('div', { class: 'note' }, notes.map(([label, text]) => h('p', {}, h('small', {}, `${label}: `), text))) : null));
  }

  const year = Number(current.slice(0, 4));
  const dates = [year, year + 1].flatMap(y => islamicDates(y, d.settings.hijriShift)).filter(({ day }) => day >= current).slice(0, 5);

  return [
    h('h1', {}, 'Month'),
    ['body', 'work', 'phone'].map(area => {
      const { done, of } = count(d, area, current);
      return h('div', { class: 'row' },
        h('strong', {}, AREAS[area]),
        h('span', { class: 'quiet' }, of === 0 ? 'Starts counting today' : of === 1 ? `${done} of 1 day` : `${done} of the last ${of} days`));
    }),
    h('p', { class: 'quiet' }, 'A day counts when you did at least one action, even the tiny version.'),
    h('h2', {}, 'Deen'),
    history.length ? history : h('p', { class: 'quiet' }, 'Nothing logged yet.'),
    button('Missed prayers', () => go('missed'), { class: 'link' }),
    h('h2', {}, 'Islamic dates ahead'),
    dates.map(({ name, day }) => h('div', { class: 'row' }, h('strong', {}, name), h('span', { class: 'quiet' }, niceDay(day, { day: 'numeric', month: 'long', year: 'numeric' })))),
    h('p', { class: 'quiet' }, 'Moon sighting can move these by a day.'),
  ];
}
