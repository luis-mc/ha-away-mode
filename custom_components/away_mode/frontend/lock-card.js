// custom:away-mode-lock-card: wraps a card for a device Away Mode runs. While it does, the card is
// dimmed, cannot be touched, and a tile says why. Otherwise it is the card itself.
//   card: the card;  entities: optional, default the card's entity
//   label: false to keep the tile's own look, only dimmed
import { define, esc, isLocked, name } from './common.js';

class LockedTile extends HTMLElement {
  setConfig(config) { this._config = config; }

  set hass(hass) {
    const { entity, icon, vertical } = this._config;
    const state = hass.states[entity];
    const line = state ? hass.formatEntityState(state) : '';
    const title = this._config.name || name(hass, entity);
    const html = `<style>
      ha-card { height: 100%; box-sizing: border-box; display: flex; align-items: center; gap: 10px; padding: 8px 10px; min-height: 56px; }
      ha-card.v { flex-direction: column; justify-content: center; text-align: center; gap: 4px; min-height: 102px; }
      ha-card > ha-icon, ha-card > ha-state-icon { flex: none; opacity: .45; }
      .t { min-width: 0; line-height: 1.3; }
      b { display: block; font-size: 14px; font-weight: 500; opacity: .55; }
      .s { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 6px; font-size: 12px; }
      .v .s { justify-content: center; }
      .s span { opacity: .65; }
      em { font-style: normal; font-size: 11px; padding: 0 6px; border-radius: 8px; border: 1px solid var(--divider-color); opacity: 1 !important; }
    </style><ha-card class="${vertical ? 'v' : ''}">${icon ? `<ha-icon icon="${esc(icon)}"></ha-icon>` : '<ha-state-icon></ha-state-icon>'}<div class="t"><b>${esc(title)}</b><div class="s"><span>${esc(line)}</span><em>Away mode</em></div></div></ha-card>`;
    if (!this.shadowRoot) this.attachShadow({ mode: 'open' });
    if (this._html !== html) this.shadowRoot.innerHTML = this._html = html;
    const auto = this.shadowRoot.querySelector('ha-state-icon');
    if (auto) Object.assign(auto, { hass, stateObj: state });
  }
}
define('away-mode-locked-tile', LockedTile);

class LockCard extends HTMLElement {
  setConfig(config) {
    if (!config.card) throw new Error('card is required');
    this._config = config;
    this._locked = undefined;
    if (!this.shadowRoot) this.attachShadow({ mode: 'open' });
    this.shadowRoot.innerHTML = `<style>
      :host { display: block; height: 100%; }
      .inner, .inner > * { display: block; height: 100%; }
      .locked { pointer-events: none; }
      .dimmed { opacity: .45; filter: grayscale(.6); }
    </style><div class="inner"></div>`;
  }

  set hass(hass) {
    this._hass = hass;
    const { card, entities = [card.entity] } = this._config;
    const locked = isLocked(hass, entities);
    if (locked !== this._locked) {
      this._locked = locked;
      this._build();
    } else if (this._card) this._card.hass = hass;
  }

  async _build() {
    const turn = (this._turn = (this._turn || 0) + 1);
    const helpers = await window.loadCardHelpers();
    if (turn !== this._turn) return;
    const { card, label = true } = this._config;
    const own = this._locked && label && card.type === 'tile';
    let el;
    if (own) {
      el = document.createElement('away-mode-locked-tile');
      el.setConfig(card);
    } else {
      el = helpers.createCardElement(card);
      el.addEventListener('ll-rebuild', (e) => { e.stopPropagation(); this._build(); }, { once: true });
    }
    el.hass = this._hass;
    this._card = el;
    const inner = this.shadowRoot.querySelector('.inner');
    inner.replaceChildren(el);
    inner.classList.toggle('locked', this._locked);
    inner.classList.toggle('dimmed', this._locked && !own);
    inner.inert = this._locked;
  }

  getCardSize() { return this._card?.getCardSize?.() || 1; }
}
define('away-mode-lock-card', LockCard, 'Away Mode lock', 'Dims a card while Away Mode runs its device');
