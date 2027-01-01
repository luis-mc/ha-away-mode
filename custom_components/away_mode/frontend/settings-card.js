// custom:away-mode-settings-card: the timings as sliders, in the order of a day. Each panel is either
// lights ON or lights OFF: morning, dark days, evening, night, then blinds and holidays. Sun times
// change daily, so sun settings are offsets, never clock times. Devices are added and removed in
// Settings > Devices & services > Away Mode, linked from the foot of the card. One card for everything
// an administrator sets: put it on any admin page.
import { define, esc } from './common.js';

const hm = (m) => `${String(Math.floor(m / 60) % 24).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
// A holiday is kept as month-day ('12-25'): it counts every year. 2028 is a leap year, so 29 Feb prints.
const dayName = (md) => new Date(`2028-${md}T12:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
const offset = (m) => (m === 0 ? 'at sunset' : `${Math.abs(m)} min ${m < 0 ? 'before' : 'after'}`);
const from = (m, sun) => (m === 0 ? `at ${sun}` : `${Math.abs(m)} min ${m < 0 ? 'before' : 'after'}`);
const after = (a, b) => `${a}–${b} min after`;
const clockRange = ([a, b]) => [`${hm(a)}–${hm(b)}`];

const AXIS = {
  sunset: { min: -120, max: 240, step: 5, mark: 0, ticks: [[-60, '−1h'], [0, 'Sunset'], [60, '+1h'], [120, '+2h'], [180, '+3h']] },
  rise: { min: 0, max: 120, step: 5, mark: 0, ticks: [[0, 'Sunrise'], [60, '+1h'], [120, '+2h']] },
  bed: { min: 1200, max: 1620, step: 5, ticks: [[1200, '20:00'], [1320, '22:00'], [1440, '00:00'], [1560, '02:00']] },
  day: { min: 420, max: 1140, step: 15, ticks: [[480, '08:00'], [660, '11:00'], [840, '14:00'], [1020, '17:00']] },
  around: (sun) => ({ min: -120, max: 120, step: 5, mark: 0, ticks: [[-60, '−1h'], [0, sun], [60, '+1h']] }),
  wake: { min: 300, max: 600, step: 5, ticks: [[360, '06:00'], [420, '07:00'], [480, '08:00'], [540, '09:00']] },
};
const plain = (max, step = 5, min = 0) => ({ min, max, step });

// A handle ties one slider thumb to one setting. A time of day is in minutes on the axis; times
// before noon are after midnight on the bedtime axis.
const mins = (key, device) => ({ key, device });
const at = (key, night) => ({ key, time: true, night });
const range = (label, axis, from, to, say) => ({ label, axis, handles: [from, to], say });
const one = (label, axis, handle, unit) => ({ label, axis, handles: [handle], say: ([a]) => [`${a}${unit}`] });
const box = (name, icon, rows) => ({ name, icon, rows });

// The panels for this install: one box per light or blind, under its name.
const periods = (hass, data) => {
  const of = (kind) => data.devices.filter((d) => d.kind === kind);
  const icon = (d) => hass.states[d.entity_id]?.attributes.icon || (d.kind === 'blind' ? 'mdi:window-shutter' : 'mdi:lightbulb');
  const each = (kind, rows) => of(kind).map((d) => box(d.name, icon(d), rows(d.id)));
  const lux = data.household.dark_level > 600;
  return [
    { title: 'Lights ON', icon: 'mdi:lightbulb-on', color: '#ffb74d', note: 'Morning, when you get up', boxes: [
      box('Getting up', 'mdi:alarm', [
        range('Weekdays', AXIS.wake, at('wake_week_from'), at('wake_week_to'), clockRange),
        range('Weekends and holidays', AXIS.wake, at('wake_free_from'), at('wake_free_to'), clockRange),
        { label: 'Only if up before', axis: plain(90), handles: [mins('dark_margin')], say: ([a]) => [`sunrise + ${a} min`] },
      ]),
      ...each('light', (id) => [one('Mornings left off', plain(100), mins('morning_skip', id), ' %')]),
    ] },
    { title: 'Lights OFF', off: true, icon: 'mdi:lightbulb-off', color: '#ffb74d', note: 'Morning, after sunrise', boxes: [
      ...each('light', (id) => [range('Off after sunrise', AXIS.rise, mins('off_from', id), mins('off_to', id), ([a, b]) => [after(a, b)])]),
      box('All lights', 'mdi:timer-sand', [one('Stay on at least', plain(90), mins('shortest_on'), ' min')]),
    ] },
    { title: 'Lights ON', icon: 'mdi:lightbulb-on', color: '#80cbc4', wide: true,
      note: 'Dark day: when the sensor says the sky is dark. Off again after a while, or left on if the evening is near', boxes: [
      box('When it is dark', 'mdi:weather-cloudy', [
        one('Sensor under', lux ? plain(10000, 100, 100) : plain(600, 10, 10), mins('dark_level'), ` ${data.unit || ''}`),
        one('For at least', plain(120, 5, 5), mins('dark_minutes'), ' min'),
        range('Checked between', AXIS.day, at('dark_start'), at('dark_end'), clockRange),
      ]),
      box('How long', 'mdi:timer-sand', [
        range('Light stays on', plain(240, 5, 10), mins('dark_shortest'), mins('dark_longest'), ([a, b]) => [`${a}–${b} min`]),
        one('Pause before the next', plain(240), mins('dark_gap'), ' min'),
      ]),
      ...each('light', (id) => [{ label: 'Use on dark days', toggle: mins('dark_days', id) }]),
    ] },
    { title: 'Lights ON', icon: 'mdi:lightbulb-on', color: '#ff8a80', note: 'Evening, around sunset. At least one every day',
      boxes: each('light', (id) => [
        range('On around sunset', AXIS.sunset, mins('on_from', id), mins('on_to', id),
          ([a, b]) => [a < 0 && b > 0 ? `${-a} min before to ${b} after` : `${offset(a)} to ${offset(b)}`]),
        one('Evenings left off', plain(100), mins('evening_skip', id), ' %'),
      ]) },
    { title: 'Lights OFF', off: true, icon: 'mdi:lightbulb-off', color: '#9fa8ff', note: 'Night, at bedtime', boxes: [
      box('Bedtime', 'mdi:bed', [
        range('Sunday to Thursday', AXIS.bed, at('bed_week_from', true), at('bed_week_to', true), clockRange),
        range('Friday and Saturday', AXIS.bed, at('bed_weekend_from', true), at('bed_weekend_to', true), clockRange),
        range('Night before a holiday', AXIS.bed, at('bed_holiday_eve_from', true), at('bed_holiday_eve_to', true), clockRange),
      ]),
    ] },
    ...(of('blind').length ? [{ title: 'Blinds', icon: 'mdi:window-shutter', color: '#ce93d8', wide: true,
      note: 'Open around sunrise, close around sunset, at a random time inside each range', boxes: [
      box('Open and close', 'mdi:clock-outline', [
        range('Open, around sunrise', AXIS.around('Sunrise'), mins('blind_open_from'), mins('blind_open_to'), ([a, b]) => [`${from(a, 'sunrise')} to ${from(b, 'sunrise')}`]),
        range('Close, around sunset', AXIS.around('Sunset'), mins('blind_close_from'), mins('blind_close_to'), ([a, b]) => [`${from(a, 'sunset')} to ${from(b, 'sunset')}`]),
      ]),
      ...each('blind', (id) => [one('Open up to', plain(100, 5, 10), mins('max_position', id), ' %')]),
    ] }] : []),
    { title: 'All year', icon: 'mdi:calendar-sync', color: '#b0bec5', wide: true, boxes: [
      box('Holidays', 'mdi:party-popper', [{ label: 'Every year on these days', dates: mins('holidays') }]),
    ] },
  ];
};

const STYLE = `<style>
  ha-card { padding: 12px 16px; container-type: inline-size; }
  :host([flat]) ha-card { padding: 0; background: none; border: 0; box-shadow: none; }
  .cols { display: grid; gap: 12px; }
  .period { min-width: 0; padding: 10px; border-radius: 16px; border-top: 6px solid var(--accent);
    background: color-mix(in srgb, var(--accent) 18%, transparent); }
  header { display: flex; gap: 10px; align-items: center; margin-bottom: 10px; }
  header ha-icon { flex: none; display: flex; align-items: center; justify-content: center; width: 44px; height: 44px;
    border-radius: 50%; background: var(--accent); color: #1c2740; --mdc-icon-size: 26px; }
  .note { font-size: 13px; color: var(--secondary-text-color); }
  .boxes { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 10px; }
  .box { min-width: 0; padding: 10px 12px 8px; border-radius: 12px; background: var(--secondary-background-color); }
  h4 ha-icon { color: var(--accent); }
  .off header ha-icon { box-sizing: border-box; background: none; border: 3px solid var(--accent); color: var(--accent); }
  @container (min-width: 640px) { .cols { grid-template-columns: repeat(2, minmax(0, 1fr)); } .wide { grid-column: 1 / -1; } }
  h3 { margin: 0; font-size: 20px; font-weight: 600; }
  h4 { display: flex; gap: 8px; align-items: center; margin: 0; font-size: 16px; font-weight: 600;
    border-bottom: 1px solid var(--divider-color); padding-bottom: 6px; }
  .head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0 8px; margin-top: 8px; font-size: 14px; }
  .val { margin-left: auto; text-align: right; color: var(--secondary-text-color); }
  .val { white-space: nowrap; }
  .val b { color: var(--primary-text-color); font-weight: 500; margin-left: 6px; white-space: nowrap; }
  .slider { position: relative; height: 32px; }
  .track, .fill { position: absolute; top: 14px; height: 4px; border-radius: 2px; }
  .track { left: 0; right: 0; background: var(--divider-color); }
  .fill { background: var(--accent); }
  .mark { position: absolute; top: 6px; width: 2px; height: 20px; margin-left: -1px; background: #ffc066; }
  input[type=range] { position: absolute; inset: 0; width: 100%; height: 32px; margin: 0; background: none;
    pointer-events: none; -webkit-appearance: none; appearance: none; touch-action: pan-y; }
  input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; width: 16px; height: 28px; border-radius: 8px;
    background: #fff; border: 3px solid var(--accent); box-sizing: border-box; pointer-events: auto; cursor: grab; }
  input[type=range]::-moz-range-thumb { width: 10px; height: 22px; border-radius: 8px; background: #fff;
    border: 3px solid var(--accent); pointer-events: auto; cursor: grab; }
  .ticks { position: relative; height: 14px; font-size: 11px; color: var(--secondary-text-color); margin: 0 8px; }
  .ticks span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
  .scale { position: relative; margin: 0 8px; height: 0; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; font-size: 14px; }
  .add { display: flex; gap: 8px; margin-top: 8px; }
  input[type=date], button { min-height: 48px; font: inherit; color: var(--primary-text-color); background: rgba(255,255,255,.08);
    border: 0; border-radius: 10px; }
  input[type=date] { flex: 1; min-width: 0; padding: 0 12px; color-scheme: dark; }
  button { display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 0 16px; cursor: pointer; }
  .chip { padding: 0 10px 0 14px; --mdc-icon-size: 18px; }
  a { color: var(--primary-color); }
  .msg { font-size: 13px; color: var(--secondary-text-color); margin-top: 8px; }
  .toggle { min-width: 88px; margin-top: 4px; }
  .toggle[aria-pressed="true"] { background: var(--accent); color: #1c2740; font-weight: 600; }
</style>`;

class AwayModeSettingsCard extends HTMLElement {
  setConfig(config) {
    if (config?.frame === false) this.toggleAttribute('flat', true);
    if (this.shadowRoot) return;
    this.attachShadow({ mode: 'open' });
    this.shadowRoot.addEventListener('input', (e) => {
      if (e.target.type !== 'range') return;
      const n = Number(e.target.dataset.r);
      const inputs = this._inputs(n);
      // Two thumbs never cross.
      const h = Number(e.target.dataset.h);
      if (h === 0 && inputs[1]) e.target.value = Math.min(Number(e.target.value), Number(inputs[1].value));
      if (h === 1) e.target.value = Math.max(Number(e.target.value), Number(inputs[0].value));
      this._paint(n, inputs.map((x) => Number(x.value)));
    });
    this.shadowRoot.addEventListener('change', (e) => {
      if (e.target.type !== 'range') return;
      const handle = this._rows[Number(e.target.dataset.r)].handles[Number(e.target.dataset.h)];
      const value = Number(e.target.value);
      this._save(handle, handle.time ? `${hm(value)}:00` : value);
    });
    this.shadowRoot.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      // The day is added on the button, not on change: the phone's picker changes while you scroll it.
      if (b.dataset.toggle !== undefined) {
        const handle = this._rows[Number(b.dataset.toggle)].toggle;
        this._save(handle, !this._value(handle));
      } else if (b.dataset.add !== undefined) {
        const picker = this.shadowRoot.querySelector(`[data-d="${b.dataset.add}"]`);
        const handle = this._rows[Number(b.dataset.add)].dates;
        if (picker.value) this._saveDates(handle, [...this._dates(handle), picker.value.slice(5)]);
        picker.value = '';
      } else if (b.dataset.remove) {
        const handle = this._rows[Number(b.parentElement.dataset.c)].dates;
        this._saveDates(handle, this._dates(handle).filter((d) => d !== b.dataset.remove));
      }
    });
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._data && !this._loading) this._load();
  }

  async _load() {
    this._loading = true;
    try {
      this._data = await this._hass.callWS({ type: 'away_mode/get' });
    } catch (err) {
      this.shadowRoot.innerHTML = `<ha-card><div style="padding:16px">${esc(err.message)}</div></ha-card>`;
      return;
    } finally {
      this._loading = false;
    }
    this._render();
  }

  getCardSize() { return 12; }
  getGridOptions() { return { columns: 'full' }; }

  _inputs(n) { return [...this.shadowRoot.querySelectorAll(`input[data-r="${n}"]`)]; }

  _value({ key, device }) {
    return device ? this._data.devices.find((d) => d.id === device).values[key] : this._data.household[key];
  }

  _dates(handle) {
    return String(this._value(handle) || '').split(',').map((d) => d.trim()).filter((d) => /^\d\d-\d\d$/.test(d));
  }

  _saveDates(handle, dates) {
    this._save(handle, [...new Set(dates)].sort().join(','));
  }

  async _save({ key, device }, value) {
    this._message = 'Saved';
    try {
      await this._hass.callWS({ type: 'away_mode/update', ...(device ? { device } : {}), values: { [key]: value } });
    } catch (err) {
      this._message = `Not saved: ${err.message}`;
    }
    await this._load();
  }

  _render() {
    this._rows = [];
    const pct = (a, v) => ((v - a.min) / (a.max - a.min)) * 100;
    const row = (r, name) => {
      const n = this._rows.push(r) - 1;
      const aria = esc(`${name}: ${r.label}`);
      if (r.toggle) {
        const on = this._value(r.toggle);
        return `<div class="head">${r.label}</div><button class="toggle" data-toggle="${n}" aria-label="${aria}" aria-pressed="${!!on}">${on ? 'Yes' : 'No'}</button>`;
      }
      if (r.dates) {
        const chips = this._dates(r.dates).map((d) => `<button class="chip" data-remove="${d}" aria-label="Remove ${dayName(d)}">${dayName(d)}<ha-icon icon="mdi:close"></ha-icon></button>`).join('') || 'None';
        return `<div class="head">${r.label}</div><div class="chips" data-c="${n}">${chips}</div>
          <div class="add"><input type="date" data-d="${n}" aria-label="${aria}"><button data-add="${n}">Add</button></div>`;
      }
      const a = r.axis;
      return `<div class="head"><span>${r.label}</span><span class="val" data-v="${n}"></span></div>
        <div class="slider" data-s="${n}"><div class="scale"><div class="track"></div><div class="fill"></div><div class="mark" hidden></div></div>
          ${r.handles.map((_, h) => `<input type="range" data-r="${n}" data-h="${h}" min="${a.min}" max="${a.max}" step="${a.step}" aria-label="${aria}">`).join('')}</div>
        ${a.ticks ? `<div class="ticks">${a.ticks.map(([v, t]) => `<span style="left:${pct(a, v)}%">${t}</span>`).join('')}</div>` : ''}`;
    };
    const part = (b) => `<div class="box"><h4><ha-icon icon="${b.icon}"></ha-icon><span>${esc(b.name)}</span></h4>${b.rows.map((r) => row(r, b.name)).join('')}</div>`;
    this.shadowRoot.innerHTML = `${STYLE}<ha-card><div class="cols">${periods(this._hass, this._data).map((p) =>
      `<section class="period${p.wide ? ' wide' : ''}${p.off ? ' off' : ''}" style="--accent:${p.color}">
        <header><ha-icon icon="${p.icon}"></ha-icon><div><h3>${p.title}</h3>${p.note ? `<div class="note">${p.note}</div>` : ''}</div></header>
        <div class="boxes">${p.boxes.map(part).join('')}</div></section>`).join('')}</div>
      <div class="msg">${esc(this._message || '')}</div>
      <div class="msg"><a href="/config/integrations/integration/away_mode">Add or remove lights, blinds and cameras</a></div></ha-card>`;
    this._rows.forEach((r, n) => {
      if (!r.handles) return;
      const values = r.handles.map((h) => this._read(h));
      const inputs = this._inputs(n);
      values.forEach((v, h) => { inputs[h].value = v; });
      // Two thumbs on one spot: keep the one that can still move on top.
      if (inputs[1]) inputs[0].style.zIndex = values[0] >= r.axis.max ? 1 : '';
      this._paint(n, values);
    });
  }

  // Position of a setting on its row's axis.
  _read(handle) {
    const value = this._value(handle);
    if (!handle.time) return Number(value);
    const [h, m] = String(value).split(':').map(Number);
    const minutes = h * 60 + m;
    return handle.night && minutes < 720 ? minutes + 1440 : minutes;
  }

  _paint(n, values) {
    const r = this._rows[n];
    const a = r.axis;
    const pct = (v) => Math.min(100, Math.max(0, ((v - a.min) / (a.max - a.min)) * 100));
    const slider = this.shadowRoot.querySelector(`[data-s="${n}"]`);
    const [from, to] = values.length > 1 ? values : [a.min, values[0]];
    Object.assign(slider.querySelector('.fill').style, { left: `${pct(from)}%`, width: `${pct(to) - pct(from)}%` });
    const mark = slider.querySelector('.mark');
    mark.hidden = a.mark === undefined;
    if (!mark.hidden) mark.style.left = `${pct(a.mark)}%`;
    this.shadowRoot.querySelector(`[data-v="${n}"]`).textContent = r.say(values)[0];
  }
}
define('away-mode-settings-card', AwayModeSettingsCard, 'Away Mode settings', 'The timings as sliders');
