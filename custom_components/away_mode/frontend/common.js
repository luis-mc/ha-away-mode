// Shared by the Away Mode cards.
export const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
export const clock = (at) => new Date(at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
export const name = (hass, id) => hass.states[id]?.attributes.friendly_name || id;

export const define = (tag, cls, title, description) => {
  if (customElements.get(tag)) return;
  customElements.define(tag, cls);
  if (title) (window.customCards ||= []).push({ type: tag, name: title, description });
};

// The integration's own entities, whatever they are called on this install.
const own = (hass, domain, fallback) => Object.values(hass.entities || {})
  .find((e) => e.platform === 'away_mode' && e.entity_id.startsWith(`${domain}.`))?.entity_id || fallback;
export const switchId = (hass) => own(hass, 'switch', 'switch.away_mode');
export const planId = (hass) => own(hass, 'sensor', 'sensor.away_mode_next_planned_switching');

// Only what the integration says it controls, and only while it is on.
export const isLocked = (hass, ids) => {
  const away = hass.states[switchId(hass)];
  return away?.state === 'on' && ids.some((id) => (away.attributes.entities || []).includes(id));
};
