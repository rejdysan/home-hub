import { clock, defaults } from './constants.js';

// The launcher requests the passive display explicitly. Also support older
// fullscreen launchers and let a regular browser opt out with ?kiosk=0.
const kioskFlag = new URLSearchParams(globalThis.location?.search).get('kiosk');
export const isKiosk =
    kioskFlag === null
        ? Boolean(globalThis.matchMedia?.('(display-mode: fullscreen)').matches)
        : kioskFlag === '1';

// Use discrete page changes only where something would otherwise be hidden.
export function rotatePages(pagers) {
    const active = pagers.filter((pager) => pager.count > 1);
    for (const pager of pagers) pager.show(0);
    if (!active.length) return;
    let page = 0;
    return setInterval(() => {
        page++;
        for (const pager of active) pager.show(page % pager.count);
    }, 15000);
}

export function modeAt(time, cfg = defaults) {
    if (time < cfg.morning_mode_start || time >= cfg.night_mode_start) return 'night';
    return time < cfg.day_mode_start ? 'morning' : 'day';
}

export function readConfig(candidate) {
    const value = { ...defaults, ...candidate };
    const starts = [value.morning_mode_start, value.day_mode_start, value.night_mode_start];
    if (
        !starts.every((t) => /^([01]\d|2[0-3]):[0-5]\d$/.test(t)) ||
        !(starts[0] < starts[1] && starts[1] < starts[2])
    )
        return defaults;
    for (const key of ['photos_tile_rotate_interval', 'nhl_tile_rotate_interval']) {
        if (!Number.isFinite(value[key]) || value[key] < 5000) value[key] = defaults[key];
    }
    return value;
}

export function schedule(callback) {
    let timer;
    function tick() {
        clearTimeout(timer);
        if (document.hidden) return;
        const now = new Date();
        callback(now, clock.format(now));
        timer = setTimeout(tick, 60015 - (Date.now() % 60000));
    }
    document.addEventListener('visibilitychange', tick);
    window.addEventListener('pageshow', tick);
    tick();
    return tick;
}
