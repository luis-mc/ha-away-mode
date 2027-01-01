// Shared by the Away Mode cards.
export const SWITCH = 'switch.away_mode';
export const PLAN = 'sensor.away_mode_next_planned_switching';
export const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
export const clock = (at) => new Date(at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
export const name = (hass, id) => hass.states[id]?.attributes.friendly_name || id;

export const define = (tag, cls, title, description) => {
  if (customElements.get(tag)) return;
  customElements.define(tag, cls);
  if (title) (window.customCards ||= []).push({ type: tag, name: title, description });
};

// Only what the integration says it controls, and only while it is on.
export const isLocked = (hass, ids, switchId = SWITCH) => {
  const away = hass.states[switchId];
  return away?.state === 'on' && ids.some((id) => (away.attributes.entities || []).includes(id));
};
