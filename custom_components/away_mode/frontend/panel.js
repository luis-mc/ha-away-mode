// The sidebar page: works on a new install without building a dashboard.
import { define } from './common.js';

class AwayModePanel extends HTMLElement {
  set hass(hass) {
    this._hass = hass;
    if (!this.shadowRoot) this._build();
    for (const el of this.shadowRoot.querySelectorAll('away-mode-card, away-mode-settings-card, ha-menu-button')) el.hass = hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    const menu = this.shadowRoot?.querySelector('ha-menu-button');
    if (menu) menu.narrow = narrow;
  }

  _build() {
    const admin = this._hass.user?.is_admin;
    this.attachShadow({ mode: 'open' }).innerHTML = `<style>
      :host { display: block; min-height: 100%; background: var(--primary-background-color); color: var(--primary-text-color); }
      header { display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px); padding: 0 12px; font-size: 20px; }
      main { display: flex; flex-direction: column; gap: 12px; padding: 12px; max-width: 1100px; margin: 0 auto; }
    </style><header><ha-menu-button></ha-menu-button>Away Mode</header>
    <main><away-mode-card></away-mode-card>${admin ? '<away-mode-settings-card></away-mode-settings-card>' : ''}</main>`;
    this.shadowRoot.querySelector('away-mode-card').setConfig({});
    this.shadowRoot.querySelector('away-mode-settings-card')?.setConfig({});
    this.shadowRoot.querySelector('ha-menu-button').narrow = this._narrow;
  }
}
define('away-mode-panel', AwayModePanel);
