export const defaults = {
    morning_mode_start: '05:30',
    day_mode_start: '08:00',
    night_mode_start: '22:00',
    nhl_tile_rotate_interval: 25000,
    photos_tile_rotate_interval: 50000,
};
export const $ = (id) => document.getElementById(id);
export function text(el, value) {
    if (el.textContent !== String(value)) el.textContent = value;
}
export function node(tag, name = '', value = '') {
    const el = document.createElement(tag);
    el.className = name;
    el.textContent = value;
    return el;
}
export const zone = 'Europe/Prague';
export const format = (options, locale = 'en-GB') =>
    new Intl.DateTimeFormat(locale, { timeZone: zone, ...options });
export const clock = format({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const iso = format({ year: 'numeric', month: '2-digit', day: '2-digit' }, 'sv-SE');
export const dateKey = (d) => iso.format(d);
export const shortDay = format({ weekday: 'short' });
export const dayLabel = format({ weekday: 'long', day: 'numeric', month: 'long' });
export const atNoon = (day) => new Date(day + 'T12:00Z');
export function offset(day, n) {
    const d = atNoon(day);
    d.setUTCDate(d.getUTCDate() + n);
    return dateKey(d);
}
