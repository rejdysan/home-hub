// Local line icons keep the entire interface usable without external assets.
const paths = {
    activity: 'M2 12h5l3-9 4 18 3-9h5',
    check: 'M4 6l2 2 4-5M4 14l2 2 4-5M14 6h7M14 14h7M4 21h17',
    calendar: 'M6 5h12q3 0 3 3v10q0 3-3 3H6q-3 0-3-3V8q0-3 3-3ZM3 10h18M8 3v4M16 3v4M8 14h1m4 0h1m-6 3h1',
    bus: 'M8 3h8q4 0 4 4v10q0 2-2 2H6q-2 0-2-2V7q0-4 4-4ZM4 12h16M8 7h8M7 15h1m8 0h1M7 19v2m10-2v2',
    bed: 'M2 19V5M2 15h20v4M2 10h8v5M10 8h8q4 0 4 4v3',
    sofa: 'M5 10V7q0-3 3-3h8q3 0 3 3v3M5 20v-2m14 2v-2M6 14v-2a2 2 0 0 0-4 0v4q0 2 2 2h16q2 0 2-2v-4a2 2 0 0 0-4 0v2Z',
    leaf: 'M5 18C0 7 12 6 21 3c0 12-4 20-16 15ZM3 21l12-11',
    sun: 'M12 7a5 5 0 1 1 0 10 5 5 0 1 1 0-10M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4',
    moon: 'M19 15A9 9 0 0 1 9 4a9 9 0 1 0 10 11Z',
    cloud: 'M6 18a4 4 0 0 1-.2-8A6 6 0 0 1 17 9a4.5 4.5 0 0 1 1 9Z',
    rain: 'M6 15a4 4 0 0 1 0-8A6 6 0 0 1 17 6a4.5 4.5 0 0 1 1 9ZM8 18l-1 3m6-3-1 3m6-3-1 3',
    snow: 'M12 2v20M3 7l18 10M3 17 21 7M9 4l3 3 3-3M9 20l3-3 3 3M3 10l4-1-1-4M18 19l-1-4 4-1M3 14l4 1-1 4M18 5l-1 4 4 1',
    storm: 'M13 2 4 14h7l-1 8 10-13h-8Z',
    wind: 'M3 8h11a3 3 0 1 0-3-3M2 12h17a2.5 2.5 0 1 0-2-4M4 16h10a3 3 0 1 1-3 3',
    drop: 'M12 2C10 6 5 11 5 15a7 7 0 0 0 14 0c0-4-5-9-7-13Z',
};
export function icon(name) {
    return (
        '<svg class="icon ' +
        name +
        '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
        paths[name] +
        '"/></svg>'
    );
}
export function initIcons() {
    for (const el of document.querySelectorAll('[data-icon]')) el.innerHTML = icon(el.dataset.icon);
}
