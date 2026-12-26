import { h, button, form, field, niceDay, toast } from '../ui.js';
import { addDays } from '../times.js';
import { getData, update, updateDay, go, today as currentDay, goalsNow, saveBackup } from '../app.js';

export function checkin(asked) {
  const d = getData(), current = currentDay();
  let day = current;
  if (asked) {
    for (let i = 0; i <= 7; i++) {
      if (addDays(current, -i) === asked && asked >= d.startedOn) {
        day = asked;
        break;
      }
    }
  }
  const log = d.days[day] ?? {}, saved = log.checkin, phoneGoals = goalsNow(d).filter(g => g.area === 'phone');

  return [
    h('h1', {}, 'Night check-in'),
    h('p', { class: 'quiet' }, niceDay(day)),
    form([
      field('What went well?', { name: 'well', rows: 2, value: saved?.well ?? '' }),
      field('What slipped?', { name: 'slipped', rows: 2, value: saved?.slipped ?? '' }),
      field('One thing for tomorrow', { name: 'tomorrow', rows: 2, value: saved?.tomorrow ?? '' }),
      phoneGoals.map(goal => {
        const logged = !!log.goals?.[goal.id];
        return h('fieldset', {},
          h('legend', {}, goal.name),
          h('div', { class: 'pair' },
            h('label', { class: 'check' },
              h('input', { type: 'radio', name: `phone:${goal.id}`, value: 'yes', checked: logged }),
              'Yes'),
            h('label', { class: 'check' },
              h('input', { type: 'radio', name: `phone:${goal.id}`, value: 'no', checked: !logged && !!saved }),
              'No')));
      }),
    ], 'Save check-in', v => {
      updateDay(day, l => {
        const goals = { ...(l.goals ?? {}) };
        for (const goal of phoneGoals) {
          const ans = v[`phone:${goal.id}`];
          if (ans === 'yes') {
            if (goals[goal.id]?.how !== 'tiny') goals[goal.id] = { area: 'phone', how: 'full' };
          } else if (ans === 'no') {
            delete goals[goal.id];
          }
        }
        return {
          checkin: {
            well: v.well.trim(),
            slipped: v.slipped.trim(),
            tomorrow: v.tomorrow.trim(),
          },
          goals,
        };
      });
      toast('Check-in saved');
      go('today', day);
    }),
    button('Weekly review', () => go('review'), { class: 'link' }),
  ];
}

export function review() {
  const d = getData(), day = currentDay(), saved = d.reviews[day];
  const save = v => {
    const entry = {
      worked: v.worked.trim(),
      smaller: v.smaller.trim(),
      change: v.change.trim(),
    };
    update(o => ({ ...o, reviews: { ...o.reviews, [day]: entry } }));
  };

  const f = form([
    field('What worked?', { name: 'worked', rows: 2, value: saved?.worked ?? '' }),
    field('What should be smaller?', { name: 'smaller', rows: 2, value: saved?.smaller ?? '' }),
    field('One change for next week', { name: 'change', rows: 2, value: saved?.change ?? '' }),
  ], 'Save review', v => {
    save(v);
    toast('Review saved');
    go('today');
  });

  return [
    h('h1', {}, 'Weekly review'),
    f,
    button('Edit actions', () => go('settings', 'goals'), { class: 'link' }),
    h('div', { class: 'buttons' }, button('Save a backup', saveBackup)),
  ];
}
