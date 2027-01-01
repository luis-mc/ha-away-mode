// custom:away-mode-settings-card: household times and the settings of every light and blind, for an
// Admin page. Each change is saved at once. Devices are added and removed in Settings > Devices &
// services > Away Mode.
import { define, esc } from './common.js';

// [label, option name]; each has a _from and a _to.
const TIMES = [
  ['Bedtime, Sunday to Thursday', 'bed_week'], ['Bedtime, Friday and Saturday', 'bed_weekend'],
  ['Bedtime before a holiday', 'bed_holiday_eve'], ['Getting up, weekdays', 'wake_week'],
  ['Getting up, weekends and holidays', 'wake_free'],
];
const MINUTES = [
  ['Blinds open, after getting up', 'blind_open'], ['Blinds close, before the first light', 'blind_close'],
];
const SINGLE = [
  ['Morning lights if up before sunrise plus', 'dark_margin'], ['A morning light stays on at least', 'shortest_on'],
];
const FIELDS = {
  on_from: 'On from, after sunset', on_to: 'On to, after sunset', evening_skip: 'Evenings off',
  off_from: 'Morning off from, after sunrise', off_to: 'Morning off to', morning_skip: 'Mornings off',
  max_position: 'Opens up to', dark_days: 'On during dark days',
};
const DARK = [
  ['Dark under (sensor unit)', 'dark_level'], ['On average for', 'dark_minutes'],
  ['Stays on at least', 'dark_shortest'], ['Stays on at most', 'dark_longest'], ['Wait before the next', 'dark_gap'],
];

class AwayModeSettingsCard extends HTMLElement {
  setConfig() {
    if (this.shadowRoot) return;
    this.attachShadow({ mode: 'open' }).addEventListener('change', (e) => this._save(e.target));
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._data && !this._loading) this._load();
  }

  async _load(message = '') {
    this._loading = true;
    try {
      this._data = await this._hass.callWS({ type: 'away_mode/get' });
    } catch (err) {
      this.shadowRoot.innerHTML = `<ha-card><div style="padding:16px">${esc(err.message)}</div></ha-card>`;
      return;
    } finally {
      this._loading = false;
    }
    this._render(message);
  }

  async _save(input) {
    const { key, device } = input.dataset;
    if (input.value === '') return;
    const value = input.type === 'checkbox' ? input.checked : input.type === 'number' ? Number(input.value) : input.value;
    let message = 'Saved';
    try {
      await this._hass.callWS({ type: 'away_mode/update', ...(device ? { device } : {}), values: { [key]: value } });
    } catch (err) {
      message = `Not saved: ${err.message}`;
    }
    await this._load(message);
  }

  _input(key, value, type, extra = '') {
    const shown = type === 'time' ? String(value).slice(0, 5) : value;
    return `<input type="${type}" data-key="${key}" value="${esc(shown)}" aria-label="${key}" ${extra}>`;
  }

  _render(message) {
    const { household, devices } = this._data;
    const pair = (label, key, type, ends = ['from', 'to']) => `<label><span>${label}</span><span>${ends
      .map((end) => this._input(`${key}_${end}`, household[`${key}_${end}`], type, type === 'number' ? 'min="0" max="120"' : ''))
      .join(' – ')}</span></label>`;
    const device = (d) => `<h3>${esc(d.name)}</h3>${Object.entries(d.limits).map(([key, limit]) => (limit
      ? `<label><span>${FIELDS[key] || key} (${limit[2]})</span>${this._input(key, d.values[key], 'number', `min="${limit[0]}" max="${limit[1]}" data-device="${d.id}"`)}</label>`
      : `<label><span>${FIELDS[key] || key}</span><input type="checkbox" data-key="${key}" data-device="${d.id}" ${d.values[key] ? 'checked' : ''}></label>`)).join('')}`;
    this.shadowRoot.innerHTML = `<style>
      .pad { padding: 14px 16px; }
      .cols { columns: 380px; column-gap: 28px; }
      section { break-inside: avoid; margin-bottom: 14px; }
      h3 { margin: 0 0 6px; font-size: 14px; font-weight: 600; }
      label { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 3px 0; font-size: 14px; }
      label > span:last-of-type:not(:first-of-type) { white-space: nowrap; }
      input { font: inherit; padding: 4px 6px; border-radius: 6px; border: 1px solid var(--divider-color);
        background: var(--secondary-background-color); color: var(--primary-text-color); }
      input[type=number] { width: 64px; }
      .msg { font-size: 13px; color: var(--secondary-text-color); }
    </style><ha-card><div class="pad"><div class="cols">
      <section><h3>Household times</h3>${TIMES.map(([l, k]) => pair(l, k, 'time')).join('')}</section>
      <section><h3>Margins (min)</h3>${MINUTES.map(([l, k]) => pair(l, k, 'number')).join('')}
        ${SINGLE.map(([l, k]) => `<label><span>${l}</span>${this._input(k, household[k], 'number', 'min="0" max="120"')}</label>`).join('')}
        <label><span>Holidays (month-day)</span>${this._input('holidays', household.holidays, 'text')}</label></section>
      <section><h3>Dark days</h3>${pair('Checked between', 'dark', 'time', ['start', 'end'])}
        ${DARK.map(([l, k]) => `<label><span>${l}</span>${this._input(k, household[k], 'number', 'min="0"')}</label>`).join('')}</section>
      ${devices.map((d) => `<section>${device(d)}</section>`).join('')}
    </div><div class="msg">${esc(message)}</div></div></ha-card>`;
  }

  getCardSize() { return 10; }
}
define('away-mode-settings-card', AwayModeSettingsCard, 'Away Mode settings', 'Household times and device settings');
