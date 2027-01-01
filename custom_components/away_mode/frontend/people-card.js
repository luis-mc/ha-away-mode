// custom:away-mode-people-card: who is home, what tracks them and since when, then the last 24 hours
// next to Away mode. It reads Home Assistant's people: nothing to set up. history: false hides the chart.
import { define, esc, switchId } from './common.js';

const ago = (at) => {
  const min = Math.max(1, Math.round((Date.now() - Date.parse(at)) / 60000));
  if (min < 60) return `${min} min`;
  return min < 2880 ? `${Math.round(min / 60)} h` : `${Math.round(min / 1440)} d`;
};
const KINDS = { gps: 'GPS', router: 'Wi-Fi', bluetooth: 'Bluetooth', bluetooth_le: 'Bluetooth' };

class AwayModePeopleCard extends HTMLElement {
  setConfig(config) {
    this._history = config?.history !== false;
    if (this.shadowRoot) return;
    this.attachShadow({ mode: 'open' }).innerHTML = `<style>
      :host { display: block; }
      ha-card { padding: 14px 16px; }
      h3 { margin: 0 0 4px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
      .row { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid var(--divider-color); }
      .row img, .row .initial { width: 36px; height: 36px; flex: none; border-radius: 50%; object-fit: cover; }
      .initial { display: flex; align-items: center; justify-content: center; background: var(--secondary-background-color); font-weight: 600; }
      .who { flex: 1; min-width: 0; font-size: 15px; }
      small { display: block; font-size: 12px; font-weight: 400; color: var(--secondary-text-color); }
      .now { text-align: right; font-weight: 500; }
      .home { color: #8fe3a8; } .bad { color: #ff9d9d; }
      .total { margin-top: 8px; font-size: 13px; color: var(--secondary-text-color); }
      .chart { margin-top: 8px; }
    </style><ha-card><h3>Who is home</h3><div class="people"></div></ha-card><div class="chart"></div>`;
  }

  set hass(hass) {
    this._hass = hass;
    const people = Object.values(hass.states).filter((s) => s.entity_id.startsWith('person.'))
      .sort((a, b) => String(a.attributes.friendly_name).localeCompare(String(b.attributes.friendly_name)));
    const total = people.length
      ? `${people.filter((p) => p.state === 'home').length} of ${people.length} home. Add a person for everyone who lives here, in Settings > People.`
      : 'No people yet: add them in Settings > People.';
    const html = `${people.map((p) => this._row(p)).join('')}<div class="total">${total}</div>`;
    const list = this.shadowRoot.querySelector('.people');
    if (list._html !== html) list.innerHTML = list._html = html;
    if (this._history) this._chart(people.map((p) => p.entity_id));
  }

  _row(p) {
    const name = p.attributes.friendly_name || p.entity_id;
    const source = this._hass.states[p.attributes.source];
    const kind = KINDS[source?.attributes.source_type];
    const tracked = source ? `${source.attributes.friendly_name || source.entity_id}${kind ? ` (${kind})` : ''}` : 'Nothing tracks this person';
    const gone = ['unknown', 'unavailable'].includes(p.state);
    const where = gone ? 'Not reporting' : { home: 'Home', not_home: 'Away' }[p.state] || p.state;
    const face = p.attributes.entity_picture
      ? `<img src="${esc(p.attributes.entity_picture)}" alt="">` : `<span class="initial">${esc(name.slice(0, 1))}</span>`;
    return `<div class="row">${face}<div class="who">${esc(name)}<small>${esc(tracked)}</small></div>
      <div class="now ${gone ? 'bad' : p.state === 'home' ? 'home' : ''}">${esc(where)}<small>for ${ago(p.last_changed)}</small></div></div>`;
  }

  async _chart(people) {
    const key = people.join();
    if (key !== this._key) {
      this._key = key;
      const helpers = await window.loadCardHelpers?.();
      if (!helpers || key !== this._key) return;
      this._graph = helpers.createCardElement({ type: 'history-graph', hours_to_show: 24,
        entities: [{ entity: switchId(this._hass), name: 'Away mode' }, ...people] });
      this.shadowRoot.querySelector('.chart').replaceChildren(this._graph);
    }
    if (this._graph) this._graph.hass = this._hass;
  }

  getCardSize() { return 6; }
}
define('away-mode-people-card', AwayModePeopleCard, 'Away Mode: who is home', 'Everyone home or away, and the last 24 hours');
