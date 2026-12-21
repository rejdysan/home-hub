import { $, text } from './constants.js';

export function storeMessage(data, msg) {
    if (msg.type === 'initial') {
        for (const key of Object.keys(data)) delete data[key];
        Object.assign(data, msg);
        data.sensors = {};
    } else if (msg.type !== 'sensors') {
        data[msg.type] = msg.data;
        return;
    }
    data.sensors ??= {};
    for (const item of msg.sensors || msg.data || []) {
        const name = item.sensor.toLowerCase().replaceAll(' ', '');
        if (!['bedroom', 'livingroom', 'balcony'].includes(name)) continue;
        (data.sensors[name] ??= {})[item.prop] = item.temp;
    }
}

export function renderSensors(data) {
    for (const id of ['bedroom', 'livingroom', 'balcony']) {
        const room = $(id);
        const s = data.sensors?.[id] || {};
        const online = data.sensor_status?.[id]?.online && data.health?.mqtt !== false && data.connected;
        text(
            room.querySelector('strong'),
            Number.isFinite(s.temperature) ? s.temperature.toFixed(1) + '°' : '—',
        );
        room.classList.toggle('offline', !online);
        text(room.querySelector('small'), online ? '' : 'Offline');
        if (id === 'balcony')
            text(
                $('outdoor'),
                [
                    Number.isFinite(s.humidity) ? Math.round(s.humidity) + '%' : null,
                    Number.isFinite(s.pressure) ? Math.round(s.pressure) + ' hPa' : null,
                ]
                    .filter(Boolean)
                    .join('  ·  '),
            );
    }
}

export function renderMetrics(data) {
    const metrics = data.connected ? data.metrics : null;
    const reading = (value, unit) => (Number.isFinite(value) ? value + unit : '—');
    text($('cpu'), reading(metrics?.cpu, '%'));
    text($('cpu-temp'), reading(metrics?.cpu_temp, '°C'));
    text($('ram'), reading(metrics?.ram_pct, '%'));
    text($('disk'), reading(metrics?.disk_pct, '%'));
}

export function renderHealth(data) {
    const issues = [];
    if (!data.connected) issues.push('Reconnecting');
    else if (data.health) {
        if (!data.health.mqtt) issues.push('Sensors offline');
        if (!data.health.database || data.feeds?.storage?.status === 'error') issues.push('Storage error');
        if (!data.health.network) issues.push('Network offline');
    }
    const label = $('health');
    label.parentNode.classList.toggle('warning', Boolean(issues.length));
    text(label, issues.join(' · ') || (data.health ? 'Home online' : 'Checking home'));
}

export function feedLabel(feed) {
    if (!feed) return 'Connecting';
    if (feed.status === 'disabled') return 'Not configured';
    const age = feed.success ? Math.max(0, Math.floor(Date.now() / 1000 - feed.success)) : null;
    if (feed.status === 'partial') return 'Partial data';
    if (feed.status === 'paused') return 'Paused';
    if (feed.status === 'error' || age > Math.max(120, (feed.interval || 0) * 2)) {
        return age == null ? 'Unavailable' : 'Stale · ' + Math.floor(age / 60) + 'm';
    }
    return '';
}
