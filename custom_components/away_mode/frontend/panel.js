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
      header > span { padding-left: 8px; font-size: 20px; }
      /* The same top bar as a dashboard: menu button and tabs. */
      /* Home Assistant pads a plugin page by the phone's top inset: pull the page back up, so the bar covers
         that strip itself, as a dashboard's does, instead of counting it twice. */
      :host { margin-top: calc(-1 * var(--safe-area-inset-top, 0px)); }
      header { position: sticky; top: 0; z-index: 4; display: flex; align-items: center; gap: 4px; height: var(--header-height, 56px); padding: var(--safe-area-inset-top, 0px) 8px 0; background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, var(--text-primary-color)); border-bottom: var(--app-header-border-bottom, none); }
      nav { display: flex; height: 100%; overflow-x: auto; }
      nav button { white-space: nowrap; height: 100%; font: inherit; font-size: 14px; font-weight: 500; color: inherit; opacity: .8; background: none; border: 0; border-bottom: 2px solid transparent; padding: 2px 16px 0; cursor: pointer; }
      nav button[aria-selected="true"] { opacity: 1; border-bottom-color: currentColor; }
      main { padding: 8px; max-width: 1100px; margin: 0 auto; display: flex; flex-direction: column; gap: 8px; }
    </style><header><ha-menu-button></ha-menu-button>
      ${admin ? '<nav><button data-tab="away-mode-card" aria-selected="true">Away</button><button data-tab="away-mode-settings-card">Settings</button></nav>' : '<span>Away Mode</span>'}</header>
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

  // The window keeps its scroll from the page before: every visit starts at the top too.
  connectedCallback() { requestAnimationFrame(() => scrollTo(0, 0)); }

  _show(tag) {
    // Every tab starts at the top.
    scrollTo(0, 0);
    // Who is home is for administrators only.
    const tags = tag === 'away-mode-card' && this._hass.user?.is_admin ? [tag, 'away-mode-people-card'] : [tag];
    const cards = tags.map((t) => {
      const card = document.createElement(t);
      // No outer box around the settings: its groups are cards of their own.
      card.setConfig?.(t === 'away-mode-settings-card' ? { frame: false } : {});
      return card;
    });
    this.shadowRoot.querySelector('main').replaceChildren(...cards);
    for (const card of cards) card.hass = this._hass;
  }
}
define('away-mode-panel', AwayModePanel);
