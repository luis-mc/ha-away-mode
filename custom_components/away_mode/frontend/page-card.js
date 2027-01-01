// custom:away-mode-card: the Away switch, what comes next and one timeline with the reason of
// every switching. On: 12 hours back and 36 ahead. Off: what it would do in the next 36 hours.
// It finds the integration's entities itself.
import { clock, define, esc, name, planId, switchId } from './common.js';

const WHY = {
  sunset: 'Sunset', bedtime: 'Bedtime', getting_up: 'Getting up', daylight: 'Daylight, after sunrise',
  before_lights: 'Evening, before the lights', dark_sky: 'Dark sky', dark_end: 'End of dark-sky stretch',
};
const LOOK = {
  on: ['mdi:lightbulb-on', 'on'], off: ['mdi:lightbulb-off', 'off'],
  open: ['mdi:window-shutter-open', 'opens'], close: ['mdi:window-shutter', 'closes'],
};
const HOUR = 3600000;
const day = (at) => {
  const days = Math.round((new Date(at).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 86400000);
  return ['Yesterday', 'Today', 'Tomorrow'][days + 1] || new Date(at).toLocaleDateString('en-GB', { weekday: 'long' });
};

class AwayModeCard extends HTMLElement {
  setConfig() {
    if (this.shadowRoot) return;
    // A ShadowRoot has no onclick property: listen, once.
    this.attachShadow({ mode: 'open' }).addEventListener('click', (e) => {
      if (e.target.closest('button')) this._hass.callService('switch', 'toggle', { entity_id: switchId(this._hass) });
    });
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  connectedCallback() { this._timer = setInterval(() => this._render(), 30000); }

  disconnectedCallback() { clearInterval(this._timer); }

  // HA gives only the next sunrise and sunset; a day either side is within a few minutes.
  _sun(from, to) {
    const attrs = this._hass.states['sun.sun']?.attributes;
    return [['next_rising', 'Sunrise', 'mdi:weather-sunset-up'], ['next_setting', 'Sunset', 'mdi:weather-sunset-down']]
      .flatMap(([key, what, icon]) => (attrs?.[key]
        ? [-1, 0, 1].map((d) => ({ at: Date.parse(attrs[key]) + d * 24 * HOUR, cls: 'sun', what, icon })) : []))
      .filter((x) => x.at >= from && x.at <= to);
  }

  // Cameras, heating, sensor and anything that does not answer.
  _status(on, attrs) {
    const states = this._hass.states;
    const count = (ids = []) => `${ids.filter((id) => states[id]?.state === 'off').length}/${ids.length}`;
    const lines = [];
    if (attrs.privacy_switches?.length) lines.push(on ? `Cameras recording ${count(attrs.privacy_switches)}` : `${attrs.privacy_switches.length} indoor cameras will record`);
    if (attrs.off_while_away?.length) lines.push(on ? `Off to save energy ${count(attrs.off_while_away)}` : `${attrs.off_while_away.map((id) => name(this._hass, id)).join(', ')} will be off`);
    const sensor = states[attrs.dark_sensor];
    if (sensor) lines.push(`${name(this._hass, attrs.dark_sensor)} ${sensor.state} · dark under ${attrs.dark_level}`);
    const gone = (attrs.entities || []).filter((id) => [undefined, 'unavailable', 'unknown'].includes(states[id]?.state));
    lines.push(gone.length ? `Not responding: ${gone.map((id) => name(this._hass, id)).join(', ')}` : 'All devices reachable');
    return lines.map((line) => `<small>${esc(line)}</small>`).join('');
  }

  // When a solar forecast expects a dark sky. A preview: the sensor decides at the time.
  _expected(attrs, from, to) {
    const watts = (attrs.dark_forecast || []).flatMap((id) => Object.entries(this._hass.states[id]?.attributes.watts || {}))
      .map(([t, w]) => [Date.parse(t), w]).sort((a, b) => a[0] - b[0]);
    const spans = [];
    let open;
    watts.forEach(([at, w], i) => {
      const end = watts[i + 1]?.[0] ?? at;
      // Zero is night.
      if (!w || w >= attrs.dark_level || end - at > HOUR) { open = undefined; return; }
      if (!open) spans.push(open = { at, end });
      open.end = end;
    });
    return spans.filter((x) => x.end - x.at >= HOUR / 2 && x.end > from && x.at <= to)
      .map((x) => ({ at: Math.max(x.at, from + 1), icon: 'mdi:weather-cloudy', what: `Dark sky expected until ${clock(x.end)}` }));
  }

  _render() {
    if (!this._hass) return;
    const away = this._hass.states[switchId(this._hass)];
    const plan = this._hass.states[planId(this._hass)];
    const html = away && plan ? this._html(away, plan) : '<ha-card><div class="pad">Away Mode is not set up.</div></ha-card>';
    if (this._last !== html) this.shadowRoot.innerHTML = this._last = html;
  }

  _html(away, plan) {
    const on = away.state === 'on';
    const now = Date.now();
    const since = on ? Date.parse(away.attributes.since || away.last_changed) : now;
    const from = on ? now - 12 * HOUR : now;
    const to = now + 36 * HOUR;
    const events = (plan.attributes.events || []).map((e) => {
      const [icon, verb] = LOOK[e.action];
      const part = e.action === 'open' && e.position < 100 ? ` ${e.position} %` : '';
      return { at: Date.parse(e.at), icon, what: `${name(this._hass, e.entity_id)} ${verb}${part}`, why: WHY[e.reason] || e.reason };
    }).filter((x) => x.at >= Math.max(from, since) && x.at <= to);
    const next = events.find((x) => x.at > now);
    const rows = [...events, ...this._expected(away.attributes, now, to), ...this._sun(from, to), { at: now, cls: 'now', icon: 'mdi:clock-outline', what: 'Now' }]
      .sort((a, b) => a.at - b.at);
    let shown;
    const list = rows.map((x) => {
      const head = day(x.at) === shown ? '' : `<li class="day">${(shown = day(x.at))}</li>`;
      return `${head}<li class="${x.cls || (x.at <= now ? 'done' : '')}"><span class="dot"><ha-icon icon="${x.icon}"></ha-icon></span>
        <span class="time">${clock(x.at)}</span><span>${esc(x.what)}${x.why ? `<small>${esc(x.why)}</small>` : ''}</span></li>`;
    }).join('');
    return `<style>
      :host { display: block; container-type: inline-size; }
      .pad { padding: 14px 16px; }
      .top { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; margin-bottom: 10px; }
      .big { font-size: 20px; font-weight: 500; }
      small { display: block; font-size: 12px; color: var(--secondary-text-color); }
      button { border: 0; border-radius: 20px; padding: 10px 18px; cursor: pointer; font: inherit; font-weight: 500;
        background: var(--primary-color); color: var(--text-primary-color, #fff); }
      ol { list-style: none; margin: 0; padding: 0; }
      li { display: flex; gap: 10px; align-items: center; padding: 3px 6px; break-inside: avoid; font-size: 15px; }
      .dot { width: 28px; height: 28px; flex: none; border-radius: 50%; display: flex; align-items: center; justify-content: center;
        background: var(--secondary-background-color); }
      .dot ha-icon { --mdc-icon-size: 18px; }
      .time { min-width: 44px; font-weight: 500; }
      .done { opacity: .6; }
      .sun { color: var(--warning-color, #e0a040); }
      .now { font-weight: 600; border-radius: 10px; background: var(--secondary-background-color); }
      .day { font-size: 13px; font-weight: 600; color: var(--secondary-text-color); padding-top: 8px; break-after: avoid; }
      @container (min-width: 700px) { ol { columns: 2; column-gap: 24px; } }
    </style><ha-card><div class="pad"><div class="top">
      <div><div class="big">${on ? 'Away mode on' : 'Away mode off'}</div>
        <small>${next ? `${on ? 'Next' : 'Would start with'}: ${esc(next.what)} at ${clock(next.at)} (${day(next.at).toLowerCase()})` : 'Nothing planned: add lights or blinds in the Away Mode settings'}</small>${this._status(on, away.attributes)}</div>
      <button>${on ? 'I’m back' : 'Leaving home'}</button></div>
      <small>${on ? 'Last 12 hours and next 36' : 'What it will do in the next 36 hours if you leave'}</small>
      <ol>${list}</ol></div></ha-card>`;
  }

  getCardSize() { return 8; }
}
define('away-mode-card', AwayModeCard, 'Away Mode', 'Switch, next move and timeline with reasons');
