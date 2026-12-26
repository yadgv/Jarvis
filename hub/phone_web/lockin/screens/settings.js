import { h, button, form, field, choice, clock, niceDay, toast } from '../ui.js';
import { PRAYERS, addDays, hijri } from '../times.js';
import { getData, update, updateDay, today, goalsNow, draw, saveBackup, restoreButton } from '../app.js';
import { hubState, connect, disconnect, sync, onHub } from '../hub.js';
import { PRAYER_NAMES } from './today.js';
import { goalsForm, placeForm, timesForm } from './forms.js';

const MONTHS = ['Muharram', 'Safar', 'Rabi al-Awwal', 'Rabi al-Thani', 'Jumada al-Ula', 'Jumada al-Akhirah', 'Rajab', 'Shaban', 'Ramadan', 'Shawwal', 'Dhul Qadah', 'Dhul Hijjah'];
const WEEKDAYS = { '0': 'Sunday', '1': 'Monday', '2': 'Tuesday', '3': 'Wednesday', '4': 'Thursday', '5': 'Friday', '6': 'Saturday' };
const SHIFTS = { '-1': '-1 day', '0': '0 days', '1': '+1 day' };

let opened = null, lastOpen, heading;

const section = (id, title, ...body) => h('details', {
  name: 'settings',
  open: opened === id,
  ontoggle: e => {
    if (e.currentTarget.open) opened = id;
    else if (opened === id) opened = null;
  },
}, h('summary', {}, title), body);

function intField(value, min, max, label) {
  const raw = String(value ?? '').trim();
  const n = Number(raw);
  if (!raw || !Number.isInteger(n) || n < min || n > max) {
    throw new Error(`${label} must be a whole number from ${min} to ${max}.`);
  }
  return n;
}

function hubStatus() {
  const { last, refused, trouble } = hubState();
  if (refused) return "Hikari didn't accept the token. Paste it again.";
  const when = last ? `Last updated ${new Date(last).toDateString() === new Date().toDateString() ? '' : niceDay(new Intl.DateTimeFormat('en-CA').format(last)) + ', '}${clock(new Date(last))}.` : 'Not updated yet.';
  return trouble ? `Can't reach the hub right now. The app still works. ${when}` : when;
}
function hikari() {
  const { token, refused } = hubState();
  const about = h('p', { class: 'quiet' }, 'Hikari gets today only: which prayers are logged, your actions, sleep and prayer times. Missed prayers, notes and your location stay on this phone.');
  if (!token || refused) {
    const where = h('p', { class: 'quiet' }, refused ? hubStatus() : '');
    if (!refused) onHub().then(yes => { if (!yes) where.textContent = "Can't reach Hikari's hub from here. Open this app from the hub's address, with Tailscale on."; });
    return [about, where, form(field("Hikari's phone token", { name: 'token', type: 'password', required: true }), 'Connect', async v => {
      await connect(v.token);
      draw();
      toast(hubState().last ? 'Connected to Hikari' : hubStatus());
    })];
  }
  const line = h('p', {}, hubStatus());
  const each = () => (line.isConnected ? line.textContent !== hubStatus() && (line.textContent = hubStatus()) : document.removeEventListener('second', each));
  setTimeout(() => document.addEventListener('second', each));
  return [about, line, h('div', { class: 'buttons' }, button('Update now', async () => { await sync(); line.textContent = hubStatus(); }), button('Disconnect', async () => {
    const gone = disconnect();
    draw();
    toast(await gone ? 'Disconnected. Hikari deleted its copy.' : "Disconnected. The hub didn't answer, so it still has its last copy.");
  }))];
}

export function settings(open) {
  if (!heading?.isConnected || open !== lastOpen) {
    opened = open ?? null;
    lastOpen = open;
  }
  heading = h('h1', {}, 'Settings');

  const d = getData(), s = d.settings, cur = today(), hd = hijri(cur, s.hijriShift ?? 0);

  const pauseRows = [];
  for (let i = 0; i <= 7; i++) {
    const day = addDays(cur, -i);
    if (day < d.startedOn) break;
    const paused = !!d.days[day]?.paused;
    pauseRows.push(h('div', { class: 'row' },
      h('div', {},
        h('span', {}, niceDay(day)),
        i === 0 || paused ? h('small', {}, paused ? (i === 0 ? 'Today, paused' : 'Paused') : 'Today') : null),
      button(paused ? 'Unpause' : 'Pause', () => updateDay(day, () => ({ paused: paused ? undefined : true })))));
  }

  return [
    heading,

    section('goals', 'Actions',
      d.mode === 'ramadan' ? h('p', { class: 'quiet' }, 'Ramadan mode is on. These are your Ramadan actions.') : null,
      goalsForm(goalsNow(d), 'Save actions', goals => {
        update(o => ({ ...o, goals: { ...o.goals, [o.mode]: goals } }));
        toast('Actions saved');
      })),

    section('place', 'Location',
      placeForm(s.place, 'Save location', place => {
        update(o => ({ ...o, settings: { ...o.settings, place } }));
        toast('Location saved');
      })),

    section('times', 'Prayer times',
      timesForm({ method: s.method, asr: s.asr, offsets: s.offsets }, s.place, 'Save prayer times', ({ method, asr }) => {
        update(o => ({ ...o, settings: { ...o.settings, method, asr } }));
        toast('Prayer times saved');
      }),
      form(h('fieldset', {},
        h('legend', {}, 'Minutes to match your mosque'),
        h('p', { class: 'quiet' }, 'Add or remove minutes per prayer, from -60 to 60.'),
        PRAYERS.map(p => field(PRAYER_NAMES[p], {
          type: 'number', min: -60, max: 60, step: 1, name: p,
          value: String(s.offsets?.[p] ?? 0),
        }))), 'Save minutes', v => {
        const offsets = {};
        for (const p of PRAYERS) {
          const raw = String(v[p] ?? '').trim();
          offsets[p] = raw === '' ? 0 : intField(raw, -60, 60, PRAYER_NAMES[p]);
        }
        update(o => ({ ...o, settings: { ...o.settings, offsets } }));
        toast('Minutes saved');
      })),

    section('hijri', 'Islamic date',
      h('p', {}, `Today's Islamic date: ${hd.day} ${MONTHS[hd.month - 1]} ${hd.year}`),
      form(choice('Moon sighting shift', 'hijriShift', SHIFTS, String(s.hijriShift ?? 0), 'Shift the date by a day for moon sighting.'),
        'Save date shift', v => {
          const hijriShift = Number(v.hijriShift);
          if (![-1, 0, 1].includes(hijriShift)) throw new Error('Choose -1, 0 or +1 day.');
          update(o => ({ ...o, settings: { ...o.settings, hijriShift } }));
          toast('Islamic date saved');
        })),

    section('focus', 'Focus timer',
      form(h('div', { class: 'pair' },
        field('Work (minutes)', { type: 'number', min: 5, max: 120, step: 1, name: 'work', value: String(s.focus?.work ?? 25) }),
        field('Break (minutes)', { type: 'number', min: 1, max: 60, step: 1, name: 'rest', value: String(s.focus?.rest ?? 5) })),
      'Save focus timer', v => {
        const work = intField(v.work, 5, 120, 'Work');
        const rest = intField(v.rest, 1, 60, 'Break');
        update(o => ({ ...o, settings: { ...o.settings, focus: { work, rest } } }));
        toast('Focus timer saved');
      })),

    section('review', 'Weekly review day',
      form(choice('Review day', 'reviewDay', WEEKDAYS, String(s.reviewDay ?? 5)),
        'Save review day', v => {
          const reviewDay = intField(v.reviewDay, 0, 6, 'Review day');
          update(o => ({ ...o, settings: { ...o.settings, reviewDay } }));
          toast('Review day saved');
        })),

    section('ramadan', 'Ramadan mode',
      h('p', { class: 'quiet' }, 'Ramadan mode uses its own actions and moves your workout to after Maghrib.'),
      h('p', {}, d.mode === 'ramadan' ? 'Ramadan mode is on.' : 'Ramadan mode is off.'),
      d.mode === 'ramadan'
        ? button('Switch to normal mode', () => { update(o => ({ ...o, mode: 'normal' })); toast('Switched to normal mode'); })
        : button('Switch to Ramadan mode', () => {
            update(o => ({
              ...o,
              mode: 'ramadan',
              goals: { ...o.goals, ramadan: o.goals.ramadan.length ? o.goals.ramadan : o.goals.normal.map(g => ({ ...g })) },
            }));
            toast('Switched to Ramadan mode');
          })),

    section('pause', 'Pause a day',
      h('p', { class: 'quiet' }, 'Paused days are left out of your counts. No reason is needed.'),
      pauseRows),

    section('hikari', 'Hikari', hikari()),

    section('backup', 'Backup',
      h('p', {}, d.lastBackup ? `Last backup: ${niceDay(d.lastBackup, { day: 'numeric', month: 'long', year: 'numeric' })}` : 'No backup saved yet.'),
      h('p', { class: 'quiet' }, 'Your full record is only on this phone. Save a backup so you do not lose it.'),
      h('div', { class: 'buttons' },
        button('Save a backup', saveBackup, { class: 'main' }),
        restoreButton())),

    section('limits', 'App limits on your phone',
      h('p', { class: 'quiet' }, 'This app cannot block other apps or read your screen time. Set limits in your phone settings instead.'),
      h('h2', {}, 'iPhone'),
      h('p', {}, 'Open Settings, tap Screen Time, then App Limits.'),
      h('h2', {}, 'Android'),
      h('p', {}, 'Open Settings, then tap Digital Wellbeing.')),
  ];
}
