// Independent entry point. The wall clock must work even when a tile fails to load.
export const zone = 'Europe/Prague';
export const format = (options, locale = 'en-GB') =>
    new Intl.DateTimeFormat(locale, { timeZone: zone, ...options });
export const clock = format({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
export const dayLabel = format({ weekday: 'long', day: 'numeric', month: 'long' });

const timeElement = globalThis.document?.getElementById('clock-time');
const dateElement = globalThis.document?.getElementById('clock-date');
let timer, onMinute;

function tick() {
    clearTimeout(timer);
    const now = new Date();
    const time = clock.format(now);
    const date = dayLabel.format(now);
    if (timeElement.textContent !== time) timeElement.textContent = time;
    if (dateElement.textContent !== date) dateElement.textContent = date;
    // Arm the next tick before handing control to any dashboard code.
    timer = setTimeout(tick, 60015 - (Date.now() % 60000));
    if (!document.hidden) onMinute?.(now, time);
}

if (timeElement && dateElement) {
    document.addEventListener('visibilitychange', tick);
    window.addEventListener('pageshow', tick);
    tick();
}

export function schedule(callback) {
    onMinute = callback;
    tick();
    return tick;
}
