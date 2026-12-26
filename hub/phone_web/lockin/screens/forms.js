import { h, button, form, field, choice, clock } from '../ui.js';
import { PRAYERS, METHODS, prayerTimes, dayOf } from '../times.js';

const AREAS = [
  ['deen', 'Deen', ['Quran 2 pages', '1 ayah']],
  ['body', 'Body', ['20 min workout', '5 squats']],
  ['work', 'Work', ['One focus block', '5 minutes']],
  ['phone', 'Phone', ['No phone in bed', 'Phone off 10 min before bed']],
];
const PRAYER_NAMES = { fajr: 'Fajr', dhuhr: 'Dhuhr', asr: 'Asr', maghrib: 'Maghrib', isha: 'Isha' };
const ASR_OPTIONS = {
  one: "When the shadow equals the object's length (Shafi'i, Maliki, Hanbali)",
  two: 'When it is twice the length (Hanafi)',
};

export function goalsForm(goals, label, onSave) {
  const byArea = Object.fromEntries(AREAS.map(([area]) => [area, goals.filter(g => g.area === area)]));

  const slot = (area, index, slotLabel, placeholder, existing) => [
    field(slotLabel, { name: `${area}${index}_name`, value: existing?.name ?? '', placeholder: placeholder?.[0] }),
    field('Tiny version for bad days', { name: `${area}${index}_tiny`, value: existing?.tiny ?? '', placeholder: placeholder?.[1] }),
    area === 'work' ? h('label', { class: 'check' },
      h('input', { type: 'checkbox', name: `${area}${index}_timer`, checked: Boolean(existing?.timer) }),
      'Use the focus timer') : null,
  ];

  const fieldsets = AREAS.map(([area, title, placeholders]) => {
    const existing = byArea[area];
    return h('fieldset', {},
      h('legend', {}, title),
      area === 'deen' ? h('p', { class: 'quiet' }, 'The five prayers are always on Today and are not entered here.') : null,
      slot(area, 0, 'First action', placeholders, existing[0]),
      slot(area, 1, 'Second action (optional)', null, existing[1]),
    );
  });

  return form(fieldsets, label, v => {
    const next = [];
    for (const [area, title] of AREAS) {
      const existing = byArea[area];
      for (let i = 0; i < 2; i++) {
        const name = v[`${area}${i}_name`].trim();
        const tiny = v[`${area}${i}_tiny`].trim();
        const timer = area === 'work' ? Boolean(v[`${area}${i}_timer`]) : false;
        if (i === 0 && !name) throw new Error(`${title} needs a first action.`);
        if (i === 1 && !name && tiny) throw new Error(`${title} needs a name for its second action.`);
        if (name && !tiny) throw new Error(`${title} needs a tiny version.`);
        if (name) next.push({ id: existing[i]?.id || crypto.randomUUID(), area, name, tiny, timer });
      }
    }
    return onSave(next);
  });
}

function getLocation() {
  if (!navigator.geolocation) {
    return Promise.reject(new Error("Location isn't available on this phone. Enter latitude and longitude below."));
  }
  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(resolve, err => {
      if (err.code === 1) reject(new Error('Location access was refused. Enter latitude and longitude below.'));
      else if (err.code === 3) reject(new Error('Location took too long. Try again or enter latitude and longitude below.'));
      else reject(new Error("Couldn't get your location. Enter latitude and longitude below."));
    }, { enableHighAccuracy: false, timeout: 15000, maximumAge: 300000 });
  });
}

export function placeForm(place, label, onSave) {
  const zone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

  const locate = button('Use my location', async () => {
    const pos = await getLocation();
    await onSave({ lat: pos.coords.latitude, lon: pos.coords.longitude, zone: zone() });
  }, { class: 'main wide' });

  const manual = form([
    h('div', { class: 'pair' },
      field('Latitude', { name: 'lat', inputMode: 'text', value: place ? String(place.lat) : '' }),
      field('Longitude', { name: 'lon', inputMode: 'text', value: place ? String(place.lon) : '' })),
    h('p', { class: 'quiet' }, 'A maps app shows them when you press and hold a spot.'),
    h('p', { class: 'quiet' }, 'Your location stays on this phone.'),
  ], label, v => {
    const latText = v.lat.trim(), lonText = v.lon.trim();
    if (!latText || !lonText) throw new Error('Enter both latitude and longitude.');
    const lat = Number(latText), lon = Number(lonText);
    if (!Number.isFinite(lat) || lat < -90 || lat > 90) throw new Error('Latitude must be between -90 and 90.');
    if (!Number.isFinite(lon) || lon < -180 || lon > 180) throw new Error('Longitude must be between -180 and 180.');
    return onSave({ lat, lon, zone: zone() });
  });

  return h('div', {}, locate, manual);
}

export function timesForm(current, place, label, onSave) {
  const preview = h('div', { class: 'note', hidden: true });
  const methodField = choice('Method', 'method', METHODS, current?.method);
  const asrField = choice('Asr', 'asr', ASR_OPTIONS, current?.asr, 'Schools differ on when Asr starts. Choose the one you follow, or match your mosque.');
  const methodSelect = methodField.querySelector('select');
  const asrSelect = asrField.querySelector('select');

  function updatePreview() {
    const method = methodSelect.value, asr = asrSelect.value;
    if (!method || !asr) {
      preview.hidden = true;
      preview.replaceChildren();
      return;
    }
    const s = { place, method, asr, offsets: current?.offsets };
    const times = prayerTimes(dayOf(new Date(), s), s);
    preview.hidden = false;
    preview.replaceChildren(
      h('p', { class: 'quiet' }, "Today's prayer times"),
      ...PRAYERS.map(p => h('div', { class: 'row' }, h('span', {}, PRAYER_NAMES[p]), h('strong', {}, clock(times[p])))),
    );
  }

  methodSelect.addEventListener('change', updatePreview);
  asrSelect.addEventListener('change', updatePreview);
  updatePreview();

  return form([methodField, asrField, preview], label, v => {
    if (!v.method) throw new Error('Choose a prayer time method.');
    if (!v.asr) throw new Error('Choose an Asr rule.');
    return onSave({ method: v.method, asr: v.asr });
  });
}
