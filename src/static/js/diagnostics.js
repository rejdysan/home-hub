import { $, node, clock } from './constants.js';
const mb = (n) => (n / 1048576).toFixed(1) + ' MiB';
const at = (t) => (t ? clock.format(t * 1000) : '—');
function panel(title, rows, series) {
    const section = node('section');
    section.append(node('h2', '', title));
    if (series?.length) {
        const points = series
            .map((n, i) => [(400 * i) / Math.max(1, series.length - 1), 100 - n].join(','))
            .join(' ');
        section.insertAdjacentHTML(
            'beforeend',
            '<svg viewBox="0 0 400 100" preserveAspectRatio="none"><polyline stroke="#7de3ca" stroke-width="2" fill="none" points="' +
                points +
                '"/></svg>',
        );
    }
    for (const [key, value] of rows) {
        const row = node('div', '', key);
        row.append(node('span', '', value));
        section.append(row);
    }
    return section;
}
let timer;
async function refresh() {
    clearTimeout(timer);
    if (document.hidden) return;
    try {
        const res = await fetch('/api/diagnostics', { signal: AbortSignal.timeout(10000) });
        if (!res.ok) throw Error();
        const d = await res.json(),
            s = d.history.at(-1) || {};
        $('status').textContent =
            d.mode +
            ' mode · ' +
            Math.floor(d.uptime / 60) +
            ' min uptime · ' +
            d.clients +
            (d.clients === 1 ? ' display' : ' displays') +
            ' · Updated ' +
            clock.format(new Date());
        $('diagnostics').replaceChildren(
            panel(
                'CPU · ' + (s.cpu ?? '—') + '%',
                [
                    ['Home Hub', s.python + '%'],
                    ['RAM', s.ram_used + ' / ' + s.ram_total + ' GiB'],
                    ['Disk', s.disk_used + ' / ' + s.disk_total + ' GiB'],
                ],
                d.history.map((r) => r.cpu),
            ),
            panel(
                'Temperature · ' + (s.cpu_temp ?? '—') + ' °C',
                [
                    ['Network', d.interfaces.join(', ') || 'Offline'],
                    ['Download', s.net_recv + ' KiB/s'],
                    ['Upload', s.net_sent + ' KiB/s'],
                ],
                d.history.map((r) => r.cpu_temp).filter(Number.isFinite),
            ),
            panel('Device health', [
                ...Object.entries(d.health).map(([k, v]) => [k, v ? 'Online' : 'Offline']),
                ...Object.entries(d.sensors).map(([k, v]) => [
                    k,
                    (v.online ? 'Online' : 'Offline') + ' · ' + v.seconds_ago + 's ago',
                ]),
            ]),
            panel('Storage', [
                ['Database', d.db.bytes ? mb(d.db.bytes) : 'Unavailable'],
                ['Oldest record (UTC)', d.db.oldest || '—'],
                [
                    'Retention check',
                    d.cleanup ? at(d.cleanup.time) + ' · ' + d.cleanup.deleted + ' removed' : 'Pending',
                ],
                ['Photos', d.photos.ready + ' ready · ' + d.photos.pending + ' pending'],
                ['Photo cache', mb(d.photos.bytes)],
            ]),
            panel(
                'Sources · last success · latency',
                Object.entries(d.feeds).map(([k, v]) => [
                    k,
                    v.status + ' · ' + at(v.success) + ' · ' + (v.ms ?? '—') + ' ms',
                ]),
            ),
            panel(
                'Processes · system CPU · RSS',
                d.processes.length
                    ? d.processes.map((p) => [
                          p.name + ' × ' + p.count,
                          p.cpu.toFixed(1) + '% · ' + mb(p.rss),
                      ])
                    : [['Unavailable', '']],
            ),
            panel(
                'Recent failures',
                d.errors.length
                    ? d.errors
                          .slice()
                          .reverse()
                          .map((e) => [e.source, e.status + ' · ' + at(e.time)])
                    : [['No recent errors', '']],
            ),
        );
    } catch {
        $('status').textContent = 'Offline · Retrying…';
    }
    timer = setTimeout(refresh, 15000);
}
document.addEventListener('visibilitychange', refresh);
refresh();
