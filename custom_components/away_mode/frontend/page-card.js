// The Away page and its pieces, for any dashboard. Off: what it will do. On: now, next, and one
// timeline, 12 hours back and 36 ahead, with the reason of every switching.
//   custom:away-mode-card          everything; `show:` picks from now, next, button, timeline
//   custom:away-mode-status-card   button and next (off: ready to leave), for a home page
//   custom:away-mode-timeline-card the timeline only
import { clock, define, esc, name, planId, switchId } from './common.js';

const HOUR = 3600000;
const DEAD = [undefined, 'unavailable', 'unknown'];
const picture = (file) => new URL(file, import.meta.url).href;
const hhmm = (value) => String(value || '').slice(0, 5);
const days = (ms) => Math.round((new Date(ms).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 86400000);
const dayName = (ms) => ['Yesterday', 'Today', 'Tomorrow'][days(ms) + 1] || new Date(ms).toLocaleDateString('en-GB', { weekday: 'long' });
const when = (ms) => (days(ms) === 1 ? 'Tomorrow ' : days(ms) ? `${new Date(ms).toLocaleDateString('en-GB', { weekday: 'short' })} ` : '') + clock(ms);
const offsetFrom = (what, min) => (Math.abs(min) < 3 ? what : `${what} ${min > 0 ? '+' : '−'}${Math.abs(min)} min`);
// A heading before the first row of each day, so the rows need only the time.
const byDay = (rows) => rows.flatMap((x, i) => (i && dayName(rows[i - 1].at) === dayName(x.at) ? [x] : [{ cls: 'day', what: dayName(x.at) }, x]));
const inTime = (ms) => {
  const min = Math.max(1, Math.round((ms - Date.now()) / 60000));
  return min < 60 ? `in ${min} min` : `in ${Math.floor(min / 60)} h ${min % 60} min`;
};
const ICONS = { on: 'mdi:lightbulb-on', off: 'mdi:lightbulb-off', open: 'mdi:window-shutter-open', close: 'mdi:window-shutter' };
const VERBS = { on: 'on', off: 'off', open: 'opens', close: 'closes' };
const SECTIONS = ['button', 'now', 'next', 'timeline'];

// Change only what differs: replacing the whole card loses the reader's place on a phone.
const patch = (from, to) => {
  const old = [...from.childNodes];
  [...to.childNodes].forEach((node, i) => {
    const was = old[i];
    if (!was) from.appendChild(node);
    else if (was.nodeName !== node.nodeName) from.replaceChild(node, was);
    else if (was.nodeType === 3) { if (was.data !== node.data) was.data = node.data; } else if (was.nodeType === 1) {
      [...was.attributes].filter((a) => !node.hasAttribute(a.name)).forEach((a) => was.removeAttribute(a.name));
      [...node.attributes].filter((a) => was.getAttribute(a.name) !== a.value).forEach((a) => was.setAttribute(a.name, a.value));
      patch(was, node);
    }
  });
  old.slice(to.childNodes.length).forEach((node) => node.remove());
};

class AwayModeCard extends HTMLElement {
  get sections() { return SECTIONS; }

  setConfig(config) {
    const show = config?.show || this.sections;
    if (!show.every((x) => SECTIONS.includes(x))) throw new Error(`show: pick from ${SECTIONS.join(', ')}`);
    this._show = show;
    if (this.shadowRoot) return;
    // A ShadowRoot has no onclick property: listen, once.
    this.attachShadow({ mode: 'open' }).addEventListener('click', (e) => {
      if (e.target.closest('button')) this._hass.callService('switch', 'toggle', { entity_id: switchId(this._hass) });
    });
    this.shadowRoot.innerHTML = `<style>
      :host { display: block; container-type: inline-size; }
      .top { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 8px; }
      .box { border-radius: var(--ha-card-border-radius, 12px); background: var(--ha-card-background, var(--card-background-color));
        padding: 14px 16px; min-height: 150px; border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color)); box-shadow: var(--ha-card-box-shadow, none); }
      h3 { margin: 0 0 8px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
      .big { font-size: 22px; font-weight: 500; line-height: 1.25; }
      .sub { margin-top: 6px; color: var(--secondary-text-color); font-size: 14px; }
      ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
      li { display: flex; gap: 8px; align-items: center; font-size: 15px; }
      li ha-icon { --mdc-icon-size: 18px; }
      button { border: 0; padding: 0; background: none; cursor: pointer; display: flex; align-items: center; }
      button img { width: 100%; }
      .ok { color: #8fe3a8; } .warn { color: #ffc066; } .bad { color: #ff9d9d; }
      .line { margin-top: 8px; }
      .line:last-child { min-height: 0; } .line .sub { margin: 0; }
      .steps { list-style: none; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 0; margin: 0; padding: 0; }
      .steps li { flex-direction: column; text-align: center; gap: 6px; position: relative; align-items: center; justify-content: flex-start; }
      .steps li::before { content: ''; position: absolute; top: 17px; left: -50%; width: 100%; height: 2px; background: var(--divider-color); }
      .steps li:first-child::before { display: none; }
      .steps li.done::before, .steps li.next::before { background: #8fe3a8; }
      .dot { width: 36px; height: 36px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
        background: var(--secondary-background-color); color: var(--secondary-text-color); position: relative; z-index: 1; }
      .done .dot { background: #8fe3a8; color: #1c2740; }
      .next .dot { background: #4f6bed; color: #fff; box-shadow: 0 0 0 4px rgba(79, 107, 237, .35); }
      .time { font-weight: 500; font-size: 15px; }
      .what { font-size: 13px; color: var(--secondary-text-color); padding: 0 4px; }
      .what small { display: block; font-size: 12px; opacity: .75; }
      .long .what { color: var(--primary-text-color); }
      .long .what small { color: var(--secondary-text-color); opacity: 1; }
      .maybe .dot { background: none; border: 2px dashed #8fa3bd; color: var(--secondary-text-color); box-sizing: border-box; }
      .next .what { color: var(--primary-text-color); }
      .steps.long { display: block; }
      .steps.long li { flex-direction: row; justify-content: flex-start; text-align: left; gap: 10px; padding: 3px 6px; break-inside: avoid; }
      .steps.long li::before { display: none; }
      .long .dot { width: 28px; height: 28px; flex: none; }
      .long .time { min-width: 44px; }
      .steps.long li.day { padding: 8px 6px 2px; font-size: 13px; font-weight: 600; color: var(--secondary-text-color); break-after: avoid; }
      .steps.routine li:not(.day) { align-items: flex-start; padding: 6px; }
      .routine .time { width: 104px; flex: none; line-height: 28px; }
      .routine .what { font-size: 14px; }
      .steps.long li.now { background: rgba(79, 107, 237, .35); border-radius: 10px; }
      .now .dot { background: #4f6bed; color: #fff; }
      .sun .dot { background: #4a4130; color: #ffc066; }
      .long .sun .what, .long .sun .time { color: #ffc066; }
      .now .what { color: var(--primary-text-color); font-weight: 600; }
      @container (min-width: 700px) { .steps.long { columns: 2; column-gap: 24px; } }
      @container (max-width: 700px) {
        .top { grid-auto-flow: row; }
        .box { min-height: 0; }
        .steps { grid-auto-flow: row; row-gap: 10px; }
        .steps li { flex-direction: row; text-align: left; gap: 10px; }
        .steps li::before { display: none; }
        .time { min-width: 108px; }
      }
    </style><div class="root"></div>`;
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  connectedCallback() { this._timer = setInterval(() => this._render(), 30000); }

  disconnectedCallback() { clearInterval(this._timer); }

  _render() {
    if (!this._hass) return;
    const away = this._hass.states[switchId(this._hass)];
    const plan = this._hass.states[planId(this._hass)];
    let html = '<div class="box">Away Mode is not set up.</div>';
    if (away?.attributes.household && plan) {
      this._a = away.attributes;
      this._events = (plan.attributes.events || []).map((e) => ({ ...e, at: Date.parse(e.at) }));
      const parts = away.state === 'on' ? this._on(away) : this._off();
      const top = this._show.filter((x) => x !== 'timeline').map((x) => parts[x]).join('');
      html = (top && `<div class="top">${top}</div>`) + (this._show.includes('timeline') ? parts.timeline : '');
    }
    const root = this.shadowRoot.querySelector('.root');
    if (root._html === html) return;
    const next = document.createElement('template');
    next.innerHTML = root._html = html;
    patch(root, next.content);
  }

  _name(id) { return esc(name(this._hass, id)); }

  _state(id) { return this._hass.states[id]?.state; }

  _button(away) {
    return `<button aria-label="${away ? 'Turn Away mode off' : 'Turn Away mode on'}"><img src="${picture(away ? 'away_back.svg' : 'away_leave.svg')}" alt="${away ? "I'm back" : 'Leaving home'}"></button>`;
  }

  // HA gives only the next sunrise and sunset; the same time on another day is within a few minutes.
  _sun() {
    const attrs = this._hass.states['sun.sun']?.attributes;
    return [['next_rising', 'Sunrise', 'mdi:weather-sunset-up'], ['next_setting', 'Sunset', 'mdi:weather-sunset-down']]
      .flatMap(([key, what, icon]) => (attrs?.[key]
        ? [-2, -1, 0, 1, 2].map((d) => ({ at: Date.parse(attrs[key]) + d * 24 * HOUR, cls: 'sun', what, icon })) : []))
      .sort((a, b) => a.at - b.at);
  }

  _sunToday() {
    const today = new Date().toDateString();
    return this._sun().filter((x) => new Date(x.at).toDateString() === today).map((x) => `${x.what} ${clock(x.at)}`).join(' · ');
  }

  _level() {
    const unit = this._hass.states[this._a.dark_sensor]?.attributes.unit_of_measurement || '';
    return `${this._a.household.dark_level} ${unit}`.trim();
  }

  // What made a planned switching happen.
  _why(e) {
    if (e.reason === 'getting_up') return e.action === 'open' ? 'Getting up' : 'Getting up, still dark';
    if (['sunset', 'blinds_sunset', 'blinds_sunrise'].includes(e.reason)) {
      const sun = e.reason === 'blinds_sunrise' ? 'Sunrise' : 'Sunset';
      const off = this._sun().filter((x) => x.what === sun).map((x) => Math.round((e.at - x.at) / 60000))
        .sort((a, b) => Math.abs(a) - Math.abs(b))[0];
      return off === undefined ? sun : offsetFrom(sun, off);
    }
    return { bedtime: 'Bedtime', daylight: 'Daylight, after sunrise',
      dark_sky: `Dark sky, sensor under ${this._level()}`, dark_end: 'End of dark-sky stretch' }[e.reason] || e.reason;
  }

  _row(e) {
    const part = e.action === 'open' && e.position < 100 ? ` ${e.position} %` : '';
    return { at: e.at, icon: ICONS[e.action], what: `${this._name(e.entity_id)} ${VERBS[e.action]}${part}`, why: this._why(e) };
  }

  // When a solar forecast expects a dark sky. A preview only: the sensor decides at the time.
  _expected(now, to) {
    const a = this._a;
    const lights = a.lights.filter((l) => l.dark_days);
    if (!lights.length) return [];
    const watts = (a.dark_forecast || []).flatMap((id) => Object.entries(this._hass.states[id]?.attributes.watts || {}))
      .map(([t, w]) => [Date.parse(t), w]).sort((x, y) => x[0] - y[0]);
    const inside = (ms) => clock(ms) >= hhmm(a.household.dark_start) && clock(ms) < hhmm(a.household.dark_end);
    const spans = [];
    let open;
    watts.forEach(([at, w], i) => {
      const end = watts[i + 1]?.[0] ?? at;
      if (w >= a.household.dark_level || !inside(at) || end - at > HOUR) { open = undefined; return; }
      if (!open) spans.push(open = { at, end });
      open.end = end;
    });
    return spans.filter((x) => x.end - x.at >= a.household.dark_minutes * 60000 && x.end > now && x.at <= to).map((x) => ({
      at: Math.max(x.at, now + 1), cls: 'maybe', icon: 'mdi:weather-cloudy', what: `Dark sky expected until ${clock(x.end)}`,
      why: `${lights.map((l) => this._name(l.entity_id)).join(', ')}: only if the sensor is under ${this._level()}` }));
  }

  _timeline({ title, list, long, routine }) {
    return `<div class="box line"><h3>${title}</h3><ol class="steps ${long ? 'long' : ''} ${routine ? 'routine' : ''}">${list.map((x) => (x.cls === 'day' ? `<li class="day">${x.what}</li>` : `<li class="${x.cls || ''}">
      <span class="dot"><ha-icon icon="${x.icon}"></ha-icon></span>
      <span class="time">${x.time}</span><span class="what">${x.what}${x.why ? `<small>${x.why}</small>` : ''}</span></li>`)).join('')}</ol></div>`;
  }

  _blinds() {
    return this._a.blinds.map((b) => `${this._name(b.entity_id).replace(/ blind$/i, '')}${b.max_position < 100 ? ` ${b.max_position} %` : ''}`).join(', ');
  }

  // A usual day, by time of day. Lights that behave alike share a line.
  _routine() {
    const a = this._a;
    const h = a.household;
    const all = a.lights.map((l) => l.entity_id);
    const names = (ids) => (ids.length === all.length && ids.length > 2 ? `All ${ids.length} lights` : ids.map((id) => this._name(id)).join(', '));
    const span = (key) => `${hhmm(h[`${key}_from`])}–${hhmm(h[`${key}_to`])}`;
    const row = (icon, time, what, why) => ({ icon, time, what, why });
    const part = (what, rows) => (rows.length ? [{ cls: 'day', what }, ...rows] : []);
    const around = (m) => (m ? `${Math.abs(m)} min ${m < 0 ? 'before' : 'after'}` : 'on time');
    const evening = new Map();
    for (const l of a.lights) {
      const key = `${around(l.on_from)} to ${around(l.on_to)}`;
      evening.set(key, [...(evening.get(key) || []), l.entity_id]);
    }
    const dark = a.dark_sensor ? a.lights.filter((l) => l.dark_days).map((l) => l.entity_id) : [];
    const blinds = a.blinds.length;
    return [
      ...part('Morning', [
        ...(all.length ? [row(ICONS.on, span('wake_week'), `${names(all)} on, if still dark`, `Weekends and holidays ${span('wake_free')}`)] : []),
        ...(blinds ? [row(ICONS.open, 'Sunrise', `Blinds open: ${this._blinds()}`, `From ${around(h.blind_open_from)} to ${around(h.blind_open_to)}`)] : []),
        ...(all.length ? [row(ICONS.off, 'Sunrise', 'Lights off', 'Once it is light')] : []),
      ]),
      ...part('Daytime', dark.length ? [row('mdi:weather-cloudy', `${hhmm(h.dark_start)}–${hhmm(h.dark_end)}`, `If the sky is dark: ${names(dark)} on for a while`,
        `Sensor under ${this._level()} for ${h.dark_minutes} min`)] : []),
      ...part('Evening', [
        ...(blinds ? [row(ICONS.close, 'Sunset', 'Blinds close', `From ${around(h.blind_close_from)} to ${around(h.blind_close_to)}`)] : []),
        ...[...evening].map(([offsets, ids]) => row(ICONS.on, 'Sunset', `${names(ids)} on`, `From ${offsets}`)),
      ]),
      ...part('Night', all.length ? [row(ICONS.off, span('bed_week'), 'Lights off, one after another', `Friday and Saturday ${span('bed_weekend')}`)] : []),
    ];
  }

  _off() {
    const a = this._a;
    const h = a.household;
    const privacy = a.privacy_switches || [];
    const saving = a.off_while_away || [];
    const li = (icon, text) => `<li><ha-icon icon="mdi:${icon}"></ha-icon>${text}</li>`;
    const check = (ok, text) => `<li class="${ok ? 'ok' : 'bad'}"><ha-icon icon="mdi:${ok ? 'check-circle' : 'alert-circle'}"></ha-icon>${text}</li>`;
    const alive = (ids) => ids.filter((id) => !DEAD.includes(this._state(id))).length;
    const reach = (ids, text) => (ids.length ? check(alive(ids) === ids.length, `${text} reachable (${alive(ids)}/${ids.length})`) : '');
    const lights = a.lights.map((l) => l.entity_id);
    const blinds = a.blinds.map((b) => b.entity_id);
    const list = this._routine();
    return {
      now: `<div class="box"><h3>At once</h3><ul>
        ${privacy.length ? li('cctv', 'Cameras record') : ''}
        ${a.person_sensors?.length && a.notify ? li('cellphone-message', 'Person seen: photo to your phone') : ''}
        ${saving.length ? li('radiator-off', `Off: ${saving.map((id) => this._name(id)).join(', ')}`) : ''}
        ${blinds.length ? li('window-shutter', `Blinds open and close: ${this._blinds()}`) : ''}
        ${li('shield-check', blinds.length ? 'Gate, garage: not touched' : 'Gate, garage, blinds: not touched')}</ul></div>`,
      next: `<div class="box"><h3>Ready to leave</h3><ul>
        ${reach(privacy, 'Cameras')}${reach(saving, 'Heating and energy')}${reach(lights, 'Lights')}${reach(blinds, 'Blinds')}
        ${li('weather-sunset', this._sunToday())}
        ${check(!lights.length || this._events.length > 0, 'Plan ready')}</ul></div>`,
      button: this._button(false),
      timeline: this._timeline({ long: true, routine: true, title: 'A day while you are away', list }),
    };
  }

  _on(state) {
    const a = this._a;
    const since = Date.parse(a.since || state.last_changed);
    const now = Date.now();
    const from = now - 12 * HOUR, to = now + 36 * HOUR;
    const events = this._events.filter((e) => e.at >= Math.max(from, since) && e.at <= to).map((e) => this._row(e)).sort((x, y) => x.at - y.at);
    const next = events.find((x) => x.at > now);
    const lights = a.lights.map((l) => l.entity_id);
    const lit = lights.filter((id) => this._state(id) === 'on');
    const offCount = (ids = []) => ids.filter((id) => this._state(id) === 'off').length;
    const line = (ids = [], text, bad) => (ids.length ? `<span class="${offCount(ids) === ids.length ? 'ok' : bad}">${text} ${offCount(ids)}/${ids.length}</span>` : '');
    const house = [line(a.privacy_switches, 'Cameras recording', 'bad'), line(a.off_while_away, 'Off to save energy', 'warn')].filter(Boolean).join(' · ');
    const gone = a.entities.filter((id) => DEAD.includes(this._state(id)));
    const sensor = this._hass.states[a.dark_sensor];
    const nowBox = `<div class="box"><h3>Now · away since ${when(since)}</h3>
      <div class="big">${!lit.length ? 'Presence lights off' : `${lit.length === lights.length ? 'All' : `${lit.length} of`} ${lights.length} lights on`}</div>
      <div class="sub">${lit.map((id) => this._name(id)).join('<br>')}</div>
      <div class="sub">${house}</div><div class="sub">${this._sunToday()}</div>
      ${sensor ? `<div class="sub">${this._name(a.dark_sensor)} ${esc(sensor.state)} · dark under ${this._level()}</div>` : ''}
      ${gone.length ? `<div class="sub bad">Not responding: ${gone.map((id) => this._name(id)).join(', ')}</div>` : ''}</div>`;
    const nextBox = `<div class="box"><h3>Next</h3>${next
      ? `<div class="big">${next.what}</div><div class="sub">${when(next.at)} · ${inTime(next.at)}</div><div class="sub">${next.why}</div>`
      : '<div class="big">Nothing planned</div><div class="sub">Add lights or blinds in the Away Mode settings</div>'}</div>`;
    const rows = events.map((x) => ({ ...x, cls: x.at <= now ? 'done' : '' }));
    rows.push(...this._expected(now, to));
    rows.push(...this._sun().filter((x) => x.at >= from && x.at <= to));
    if (since >= from) rows.push({ at: since, cls: 'done', icon: 'mdi:home-export-outline', what: 'Away mode on' });
    const timed = rows.sort((x, y) => x.at - y.at).map((x) => ({ ...x, time: clock(x.at) }));
    const list = byDay([...timed.filter((x) => x.at <= now), { at: now, cls: 'now', icon: 'mdi:clock-outline', time: clock(now), what: 'Now' },
      ...timed.filter((x) => x.at > now)]);
    return { now: nowBox, next: nextBox, button: this._button(true), timeline: `${this._timeline({ long: true, title: 'Last 12 hours and next 36', list })}
      <div class="box line"><div class="sub">The plan runs on until you turn Away mode off.</div></div>` };
  }

  getCardSize() { return this._show?.includes('timeline') ? 8 : 3; }
}
define('away-mode-card', AwayModeCard, 'Away Mode', 'Switch, next move and timeline with reasons');

class AwayModeStatusCard extends AwayModeCard {
  get sections() { return ['button', 'next']; }
}
define('away-mode-status-card', AwayModeStatusCard, 'Away Mode status', 'Small: the button and the next move');

class AwayModeTimelineCard extends AwayModeCard {
  get sections() { return ['timeline']; }
}
define('away-mode-timeline-card', AwayModeTimelineCard, 'Away Mode timeline', 'What was done and what comes next');
