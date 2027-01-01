// The sidebar page: works on a new install without building a dashboard. Settings are for admins.
import { define } from './common.js';

class AwayModePanel extends HTMLElement {
  set hass(hass) {
    this._hass = hass;
    if (!this.shadowRoot) this._build();
    for (const el of this.shadowRoot.querySelectorAll('away-mode-card, away-mode-people-card, away-mode-settings-card, ha-menu-button')) el.hass = hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    const menu = this.shadowRoot?.querySelector('ha-menu-button');
    if (menu) menu.narrow = narrow;
  }

  _build() {
    const admin = this._hass.user?.is_admin;
    this.attachShadow({ mode: 'open' }).innerHTML = `<style>
      /* No background of its own: Home Assistant draws it, and one behind the app stays visible. */
      :host { display: block; min-height: 100%; color: var(--primary-text-color); }
      header { display: flex; align-items: center; gap: 8px; min-height: var(--header-height, 56px); padding: 0 12px; font-size: 20px; }
      header span { flex: 1; }
      button { font: inherit; font-size: 15px; color: inherit; background: none; border: 0; border-bottom: 3px solid transparent; padding: 10px 12px; cursor: pointer; }
      button[aria-selected="true"] { border-bottom-color: var(--primary-color); font-weight: 600; }
      main { padding: 12px; max-width: 1100px; margin: 0 auto; display: flex; flex-direction: column; gap: 8px; }
    </style><header><ha-menu-button></ha-menu-button><span>Away Mode</span>
      ${admin ? '<button data-tab="away-mode-card" aria-selected="true">Away</button><button data-tab="away-mode-settings-card">Settings</button>' : ''}</header>
    <main></main>`;
    this.shadowRoot.addEventListener('click', (e) => {
      const tab = e.target.closest('button[data-tab]');
      if (!tab) return;
      for (const b of this.shadowRoot.querySelectorAll('button[data-tab]')) b.setAttribute('aria-selected', b === tab);
      this._show(tab.dataset.tab);
    });
    this.shadowRoot.querySelector('ha-menu-button').narrow = this._narrow;
    this._show('away-mode-card');
  }

  _show(tag) {
    // Who is home is for administrators only.
    const tags = tag === 'away-mode-card' && this._hass.user?.is_admin ? [tag, 'away-mode-people-card'] : [tag];
    const cards = tags.map((t) => {
      const card = document.createElement(t);
      card.setConfig?.({});
      return card;
    });
    this.shadowRoot.querySelector('main').replaceChildren(...cards);
    for (const card of cards) card.hass = this._hass;
  }
}
define('away-mode-panel', AwayModePanel);
