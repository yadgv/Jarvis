import { h, button } from '../ui.js';
import { placeForm, timesForm, goalsForm } from './forms.js';

const ZERO_OFFSETS = { fajr: 0, dhuhr: 0, asr: 0, maghrib: 0, isha: 0 };

function readDraftTimes(root) {
  const f = root.querySelector('form');
  if (!f) return null;
  const method = f.elements.method?.value || null;
  const asr = f.elements.asr?.value || null;
  return method || asr ? { method, asr } : null;
}

function readDraftGoals(root, prev) {
  const f = root.querySelector('form');
  if (!f) return prev;
  const next = [];
  for (const area of ['deen', 'body', 'work', 'phone']) {
    const existing = prev.filter(g => g.area === area);
    for (let i = 0; i < 2; i++) {
      const name = f.elements[`${area}${i}_name`]?.value.trim() ?? '';
      const tiny = f.elements[`${area}${i}_tiny`]?.value.trim() ?? '';
      const timer = area === 'work' ? Boolean(f.elements[`${area}${i}_timer`]?.checked) : false;
      if (name || tiny || timer || i === 0) { // an empty first action keeps the second one in its place
        next.push({ id: existing[i]?.id || crypto.randomUUID(), area, name, tiny, timer });
      }
    }
  }
  return next;
}

export function setup(onDone) {
  let step = 1, place = null, times = null, goals = [];
  const root = h('div');

  const back = () => {
    if (step === 2) times = readDraftTimes(root);
    if (step === 3) goals = readDraftGoals(root, goals);
    step--;
    render();
  };

  function render() {
    const titles = ['Your location', 'Prayer times', 'Your daily actions', 'App limits'];
    let body;
    if (step === 1) {
      body = placeForm(place, 'Next', next => { place = next; step = 2; render(); });
    } else if (step === 2) {
      body = timesForm(times, place, 'Next', next => { times = next; step = 3; render(); });
    } else if (step === 3) {
      body = goalsForm(goals, 'Next', next => { goals = next; step = 4; render(); });
    } else {
      body = [
        h('p', {}, 'This app cannot block other apps. Set daily limits in your phone settings.'),
        h('h2', {}, 'iPhone'),
        h('p', {}, 'Open Settings, then Screen Time, then App Limits.'),
        h('h2', {}, 'Android'),
        h('p', {}, 'Open Settings, then Digital Wellbeing.'),
        h('p', { class: 'quiet' }, 'Wording varies by phone.'),
        button('Start', () => onDone({
          settings: { place, method: times.method, asr: times.asr, offsets: { ...ZERO_OFFSETS }, hijriShift: 0 },
          goals,
        }), { class: 'main wide' }),
      ];
    }

    root.replaceChildren(
      ...[
        h('h1', {}, titles[step - 1]),
        h('p', { class: 'quiet' }, `Step ${step} of 4`),
        step > 1 ? button('Back', back, { class: 'link' }) : null,
        body,
      ].flat(Infinity).filter(Boolean)
    );
    scrollTo(0, 0);
  }

  render();
  return root;
}
