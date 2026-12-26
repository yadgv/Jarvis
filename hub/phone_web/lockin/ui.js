// Small page helpers. Text always goes in as text, so nothing typed can become HTML.
export function h(tag, props = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null) continue;
    if (k === 'class') e.className = v;
    else if (k === 'list' || k.includes('-')) e.setAttribute(k, v);
    else e[k] = v;
  }
  e.append(...children.flat(Infinity).filter(c => c != null && c !== false));
  return e;
}

let timer;
export function toast(text) {
  const t = document.getElementById('toast');
  t.textContent = text;
  clearTimeout(timer);
  timer = setTimeout(() => { t.textContent = ''; }, 5000);
}

// Runs a button's action once at a time and shows what went wrong, if anything.
export const button = (label, action, props = {}) => h('button', { type: 'button', ...props, onclick: async e => {
  const b = e.currentTarget;
  b.disabled = true;
  toast('');
  try { await action(); } catch (err) { toast(err.message); }
  b.disabled = false;
} }, label);

// Calls action with the typed values as a plain object.
export function form(fields, label, action) {
  const f = h('form', { onsubmit: async e => {
    e.preventDefault();
    toast('');
    try { await action(Object.fromEntries(new FormData(f))); } catch (err) { toast(err.message); }
  } }, fields, h('button', { class: 'main' }, label));
  return f;
}

export const field = (label, props = {}, hint) => h('label', { class: 'field' }, h('span', {}, label),
  h(props.rows ? 'textarea' : 'input', { type: props.rows ? undefined : 'text', autocomplete: 'off', ...props }), hint && h('small', {}, hint));

export const choice = (label, name, options, value, hint) => h('label', { class: 'field' }, h('span', {}, label),
  h('select', { name, required: true }, value ? null : h('option', { value: '' }, 'Choose one'),
    Object.entries(options).map(([v, text]) => h('option', { value: v, selected: v === String(value) }, text))), hint && h('small', {}, hint));

export const clock = at => at.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
export const niceDay = (day, how = { weekday: 'long', day: 'numeric', month: 'long' }) => new Date(day + 'T12:00').toLocaleDateString(undefined, how);

// For drawings written in our own code only, never for anything typed.
export function drawing(markup) {
  const t = document.createElement('template');
  t.innerHTML = markup;
  return t.content.firstElementChild;
}
export const icon = paths => drawing(`<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`);
