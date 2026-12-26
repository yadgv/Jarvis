import {
  CalculationMethod,
  Coordinates,
  HighLatitudeRule,
  Madhab,
  PolarCircleResolution,
  PrayerTimes,
} from './vendor/adhan.js';

export const PRAYERS = ['fajr', 'dhuhr', 'asr', 'maghrib', 'isha'];

export const METHODS = {
  MuslimWorldLeague: 'Muslim World League',
  Egyptian: 'Egypt',
  Karachi: 'Karachi',
  UmmAlQura: 'Umm al-Qura',
  Dubai: 'Dubai',
  MoonsightingCommittee: 'Moonsighting Committee',
  NorthAmerica: 'North America',
  Kuwait: 'Kuwait',
  Qatar: 'Qatar',
  Singapore: 'Singapore',
  Tehran: 'Tehran',
  Turkey: 'Turkey',
};

const hijriFmt = new Intl.DateTimeFormat('en-u-ca-islamic-umalqura-nu-latn', {
  timeZone: 'UTC',
  day: 'numeric',
  month: 'numeric',
  year: 'numeric',
});

const KEY_DATES = [
  [9, 1, 'Ramadan starts'],
  [10, 1, 'Eid al-Fitr'],
  [12, 9, 'Arafah'],
  [12, 10, 'Eid al-Adha'],
  [1, 10, 'Ashura'],
];

function parseDay(day) {
  return day.split('-').map(Number);
}

function dateInZone(date, zone) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: zone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(date);
  const part = type => parts.find(p => p.type === type).value;
  return `${part('year')}-${part('month')}-${part('day')}`;
}

export function addDays(day, n) {
  const [y, m, d] = parseDay(day);
  return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
}

function calculate(day, s) {
  const makeParams = CalculationMethod[s.method];
  if (!makeParams) throw new Error(`Unknown calculation method: ${s.method}`);

  const coords = new Coordinates(s.place.lat, s.place.lon);
  const params = makeParams();
  params.madhab = s.asr === 'two' ? Madhab.Hanafi : Madhab.Shafi;
  // The library's own advice only looks at the north.
  params.highLatitudeRule = Math.abs(s.place.lat) > 48 ? HighLatitudeRule.SeventhOfTheNight : HighLatitudeRule.MiddleOfTheNight;
  params.polarCircleResolution = PolarCircleResolution.AqrabYaum;
  for (const p of PRAYERS) params.adjustments[p] = s.offsets?.[p] ?? 0;

  const [y, m, d] = parseDay(day);
  const pt = new PrayerTimes(coords, new Date(y, m - 1, d, 12), params);
  return { fajr: pt.fajr, dhuhr: pt.dhuhr, asr: pt.asr, maghrib: pt.maghrib, isha: pt.isha };
}

export function prayerTimes(day, s) {
  let shift = 0, t = calculate(day, s);
  // Near the date line the library's day can be the neighbouring one.
  const got = dateInZone(t.dhuhr, s.place.zone);
  if (got !== day) { shift = got > day ? -1 : 1; t = calculate(addDays(day, shift), s); }
  // In far north and south summers a fixed wait after Maghrib can run past the next Fajr.
  if (Math.abs(s.place.lat) > 48) {
    const { fajr } = calculate(addDays(day, shift + 1), s);
    if (t.isha >= fajr) t.isha = new Date((+t.maghrib + +fajr) / 2);
  }
  return t;
}

// A day runs from Fajr to the next Fajr.
export function dayOf(now, s) {
  const d = dateInZone(now, s.place.zone);
  if (now < prayerTimes(d, s).fajr) return addDays(d, -1);
  if (now >= prayerTimes(addDays(d, 1), s).fajr) return addDays(d, 1);
  return d;
}

export function nextPrayer(now, s) {
  const day = dayOf(now, s);
  const times = prayerTimes(day, s);
  for (const name of PRAYERS) {
    if (times[name] > now) return { name, at: times[name] };
  }
  return { name: 'fajr', at: prayerTimes(addDays(day, 1), s).fajr };
}

export function placeIsOld(s, zone) {
  return s.place.zone !== zone;
}

export function hijri(day, shift = 0) {
  const [y, m, d] = parseDay(shift ? addDays(day, -shift) : day);
  const parts = hijriFmt.formatToParts(new Date(Date.UTC(y, m - 1, d, 12)));
  const num = type => Number(parts.find(p => p.type === type).value);
  return { day: num('day'), month: num('month'), year: num('year') };
}

export function islamicDates(year, shift = 0) {
  const out = [];
  const prefix = `${year}-`;
  for (let day = `${year}-01-01`; day.startsWith(prefix); day = addDays(day, 1)) {
    const h = hijri(day, shift);
    for (const [month, d, name] of KEY_DATES) {
      if (h.month === month && h.day === d) out.push({ name, day });
    }
  }
  return out;
}
