import { $, text, node, clock } from './constants.js';

export function countdown(bus, now) {
    if (!bus) return '';
    const seconds = bus.departure == null ? (bus.mins == null ? null : bus.mins * 60) : bus.departure - now;
    if (seconds === null) return '—';
    if (seconds < -30) return '';
    return seconds < 60 ? 'Now' : Math.floor(seconds / 60) + ' min';
}

function row() {
    const el = node('div', 'bus');
    for (const cls of ['line', 'destination', 'eta', 'countdown']) el.append(node('span', cls));
    return el;
}

export function renderTransport(data, now) {
    for (const name of ['malesicka', 'olgy']) {
        const container = $(name);
        if (!container.children.length)
            container.append(...Array.from({ length: 5 }, row), node('p', 'empty'));
        const buses = (data?.[name] || []).filter((bus) => countdown(bus, now));
        const empty = container.lastElementChild;
        empty.hidden = !!buses.length;
        if (!empty.hidden) text(empty, data ? 'No upcoming buses' : 'Departures unavailable');
        for (let i = 0; i < 5; i++) {
            const item = container.children[i],
                bus = buses[i];
            if (item.hidden === Boolean(bus)) item.hidden = !bus;
            if (!bus) continue;
            const [line, direction, eta, mins] = item.children;
            text(line, bus.line);
            if (line.dataset.line !== bus.line) line.dataset.line = bus.line;
            text(direction, bus.direction);
            const delay = Math.round((bus.delay_seconds || 0) / 60);
            const time = bus.departure ? clock.format(bus.departure * 1000) : '—';
            text(eta, time + (delay ? '  ' + (delay > 0 ? '+' : '') + delay + 'm' : ''));
            eta.classList.toggle('late', delay > 0);
            text(mins, countdown(bus, now));
            mins.classList.toggle('now', mins.textContent === 'Now');
        }
    }
}
