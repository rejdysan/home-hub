import { $, text, defaults, dateKey, clock } from './constants.js';
import { initIcons } from './icons.js';
import { updateClock } from './clock.js';
import { isKiosk, modeAt, readConfig, schedule } from './kiosk.js';
import { connect } from './websocket.js';
import { storeMessage, renderSensors, renderHealth, renderMetrics, feedLabel } from './updates.js';
import { renderWeather, moveMarker } from './weather.js';
import { renderTransport } from './transport.js';
import { bindCalendar, calendar, closeCalendar } from './calendar.js';
import { renderTasks, stopTaskPages, layoutTaskPages } from './todoist.js';
import { NhlTile } from './nhl.js';
import { PhotoTile } from './photos.js';

const data = {};
let cfg = defaults,
    mode,
    connected = false;
try {
    cfg = readConfig(JSON.parse(localStorage.getItem('kiosk')));
} catch {}
if (isKiosk) {
    document.body.dataset.kiosk = 'true';
    const health = $('health').parentNode;
    health.removeAttribute('href');
    health.removeAttribute('aria-label');
    health.setAttribute('role', 'status');
}
initIcons();
let calendarOpen = false;
bindCalendar(resizeTiles, (open) => {
    calendarOpen = open;
    if (open) {
        NhlTile.hide();
        PhotoTile.hide();
    } else {
        if (mode === 'day') PhotoTile.start(cfg.photos_tile_rotate_interval);
        render('initial');
    }
});
document.addEventListener(
    'error',
    (e) => {
        if (e.target instanceof HTMLImageElement && e.target.closest('#nhl-body'))
            e.target.style.visibility = 'hidden';
    },
    true,
);

function labels() {
    for (const el of document.querySelectorAll('[data-feed]')) {
        if (el.dataset.feed === 'nhl' && mode !== 'day') continue;
        if (el.dataset.feed === 'todoist' && mode !== 'morning') continue;
        const feed = data.feeds?.[el.dataset.feed];
        let value = feedLabel(feed);
        if (el.dataset.feed === 'weather' && !data.weather) {
            text($('weather-empty'), feed?.status === 'error' ? 'Forecast unavailable' : 'Loading forecast…');
        }
        if (!value && el.dataset.feed === 'weather' && feed?.success)
            value = 'Updated ' + clock.format(feed.success * 1000);
        text(el, connected ? value : 'Offline');
        el.classList.toggle('late', !connected || ['partial', 'error'].includes(feed?.status));
    }
}

function render(topic, now = new Date()) {
    if (mode === 'night' || document.hidden) return;
    const needs = (key) => topic === 'initial' || topic === key;
    if (needs('health') || needs('feeds')) renderHealth(data);
    if (needs('metrics')) renderMetrics(data);
    if (needs('feeds')) labels();
    if (needs('nameday')) text($('nameday'), data.nameday ? 'Name day · ' + data.nameday : '');
    if (needs('sensors') || needs('sensor_status') || needs('health')) renderSensors(data);
    if (needs('calendar')) calendar(data.calendar, dateKey(now), true);
    if (calendarOpen) return;
    if (needs('transport')) renderTransport(data.transport, now.getTime() / 1000);
    if (needs('weather')) renderWeather(data.weather, now);
    if (mode === 'morning' && needs('todoist')) renderTasks(data.todoist);
    if (mode === 'day' && needs('nhl')) NhlTile.update(data.nhl, cfg.nhl_tile_rotate_interval);
}

function stop() {
    closeCalendar();
    stopTaskPages();
    calendarOpen = false;
    NhlTile.hide();
    PhotoTile.hide();
    mode = null;
}
document.addEventListener('visibilitychange', () => {
    if (document.hidden) stop();
});
let day;
const tick = schedule((now, time) => {
    const date = updateClock(now);
    const next = modeAt(time, cfg);
    if (mode !== next) {
        stop();
        mode = next;
        document.body.dataset.mode = mode;
        if (mode === 'day') PhotoTile.start(cfg.photos_tile_rotate_interval);
        render('initial', now);
    } else if (mode !== 'night') {
        labels();
        calendar(data.calendar, date);
        if (!calendarOpen) {
            renderTransport(data.transport, now.getTime() / 1000);
            if (date !== day) renderWeather(data.weather, now);
            else moveMarker(now);
        }
    }
    day = date;
});

function resizeTiles() {
    if (isKiosk && mode === 'morning') layoutTaskPages();
    if (mode !== 'day' || calendarOpen) return;
    NhlTile.update(data.nhl, cfg.nhl_tile_rotate_interval, true);
    PhotoTile.resize();
}
window.addEventListener('resize', resizeTiles);
async function config() {
    try {
        const res = await fetch('/api/config', { signal: AbortSignal.timeout(8000) });
        if (!res.ok) throw Error(res.status);
        const value = readConfig(await res.json());
        if (JSON.stringify(cfg) !== JSON.stringify(value)) {
            cfg = value;
            stop();
            tick();
        }
        try {
            localStorage.setItem('kiosk', JSON.stringify(cfg));
        } catch {}
    } catch {
        setTimeout(config, 60000);
    }
}
config();
connect(
    (msg) => {
        storeMessage(data, msg);
        data.connected = connected;
        render(msg.type);
    },
    (ok) => {
        connected = ok;
        data.connected = ok;
        if (!ok) {
            render('metrics');
            render('health');
            render('feeds');
        }
    },
);
