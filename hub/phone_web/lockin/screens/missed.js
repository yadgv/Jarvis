import { h, button, form, choice, niceDay } from '../ui.js';
import { PRAYERS } from '../times.js';
import { getData, update, go, today as currentDay } from '../app.js';
import { PRAYER_NAMES } from './today.js';

export function missed() {
  const d = getData();
  const list = [...d.missed.filter(m => !m.doneOn), ...d.missed.filter(m => m.doneOn)];

  return [
    h('h1', {}, 'Missed prayers'),
    h('p', { class: 'quiet' }, 'Scholars differ on making up prayers missed on purpose. Use this list if it helps you.'),
    form([choice('Prayer', 'prayer', PRAYER_NAMES)], 'Add', v => {
      if (!PRAYERS.includes(v.prayer)) return;
      const id = crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
      update(o => ({ ...o, missed: [...o.missed, { id, prayer: v.prayer, addedOn: currentDay(), doneOn: null }] }));
    }),
    list.length ? list.map(({ id, prayer, addedOn, doneOn }) => {
      const name = PRAYER_NAMES[prayer] ?? prayer;
      return h('div', { class: 'row' },
        h('div', {},
          h('strong', {}, name),
          h('small', {}, doneOn ? `Added ${niceDay(addedOn)}, made up ${niceDay(doneOn)}` : `Added ${niceDay(addedOn)}`)),
        button(doneOn ? 'Undo' : 'Made up', () => update(o => ({
          ...o,
          missed: o.missed.map(m => (m.id === id ? { ...m, doneOn: doneOn ? null : currentDay() } : m)),
        })), { 'aria-label': `${doneOn ? 'Undo' : 'Made up'} ${name}` }),
        button('Remove', () => update(o => ({
          ...o,
          missed: o.missed.filter(m => m.id !== id),
        })), { class: 'link', 'aria-label': `Remove ${name}` }));
    }) : h('p', { class: 'quiet' }, 'Nothing on the list.'),
    button('Back to month', () => go('month'), { class: 'link' }),
  ];
}
