import { $, text, node, atNoon, shortDay, dateKey, clock } from './constants.js';
import { icon } from './icons.js';

function symbol(code, night = false) {
    if (code < 2) return night ? 'moon' : 'sun';
    if (code >= 95) return 'storm';
    if ((code >= 71 && code <= 77) || code === 85 || code === 86) return 'snow';
    return code >= 51 ? 'rain' : 'cloud';
}

let forecast = '',
    series = '',
    lastDate;
export function renderWeather(w, now) {
    $('weather-empty').hidden = !!w;
    $('weather-body').hidden = !w;
    if (!w) return;
    $('condition').innerHTML = icon(symbol(w.code, !w.is_day));
    text($('degrees'), w.temp + '°');
    text($('description'), w.desc);
    text($('feels'), 'Feels like ' + w.feels + '°');
    $('details').replaceChildren(
        ...[
            ['Wind', w.wind + ' km/h'],
            ['Humidity', w.hum + '%'],
            ['Pressure', w.pres + ' hPa'],
            ['UV index', w.uv],
            ['Visibility', w.vis + ' km'],
            ['Clouds', w.cloud + '%'],
        ].map(([label, value]) => {
            const el = node('div');
            el.append(node('small', '', label), node('b', '', value));
            return el;
        }),
    );
    const f = w.forecast,
        key = JSON.stringify(f);
    if (f && (forecast !== key || lastDate !== dateKey(now))) {
        forecast = key;
        lastDate = dateKey(now);
        const min = Math.min(...f.temperature_2m_min),
            max = Math.max(...f.temperature_2m_max);
        $('forecast').replaceChildren(
            ...f.time.map((day, i) => {
                const item = node('div', 'forecast-day');
                const lo = f.temperature_2m_min[i],
                    hi = f.temperature_2m_max[i];
                const name = node('span', '', day === lastDate ? 'Today' : shortDay.format(atNoon(day)));
                const mark = node('i');
                mark.innerHTML = icon(symbol(f.weather_code[i]));
                const range = node('div', 'range');
                const fill = node('i');
                fill.style.left = (100 * (lo - min)) / Math.max(1, max - min) + '%';
                fill.style.width = (100 * (hi - lo)) / Math.max(1, max - min) + '%';
                range.append(fill);
                item.append(
                    name,
                    mark,
                    node('b', '', Math.round(hi) + '°'),
                    range,
                    node('small', '', Math.round(lo) + '°'),
                );
                return item;
            }),
        );
    }
    const hourly = JSON.stringify(w.hourly);
    if (hourly !== series) {
        series = hourly;
        drawGraph(w.hourly);
    }
    moveMarker(now);
}

let plot;
function drawGraph(hourly) {
    const host = $('graph');
    plot = null;
    if (!hourly?.time?.length) {
        host.replaceChildren();
        return;
    }
    const temps = hourly.temperature_2m,
        feels = hourly.apparent_temperature;
    const min = Math.min(...temps, ...feels),
        max = Math.max(...temps, ...feels);
    const x = (i) => 18 + (524 * i) / (temps.length - 1);
    const y = (v) => 76 - (44 * (v - min)) / Math.max(1, max - min);
    const line = (values) =>
        values.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join(' ');
    const labels = hourly.time
        .map((t, i) =>
            i % 4 ? '' : '<text x="' + x(i) + '" y="106">' + Number(t.slice(11, 13)) + 'h</text>',
        )
        .join('');
    const peaks = [...new Set([Math.max(...temps), Math.min(...temps)])]
        .map(
            (v) =>
                '<text class="peak" x="' +
                x(temps.indexOf(v)) +
                '" y="' +
                (y(v) - 10) +
                '">' +
                Math.round(v) +
                '°</text>',
        )
        .join('');
    host.innerHTML =
        '<svg viewBox="0 0 560 112" role="img" aria-label="Hourly temperature and feels-like forecast">' +
        '<path fill="none" stroke="#7186a4" stroke-width="2" stroke-dasharray="4 5" d="' +
        line(feels) +
        '"/>' +
        '<path fill="none" stroke="var(--accent)" stroke-width="3" d="' +
        line(temps) +
        '"/>' +
        labels +
        peaks +
        '<circle id="now" r="5" fill="#fff" stroke="#15372f" stroke-width="2"/></svg>';
    plot = { hours: hourly.time, temps, x, y };
}

export function moveMarker(now) {
    if (!plot) return;
    const { hours, temps, x, y } = plot;
    const hhmm = clock.format(now);
    const i = hours.indexOf(dateKey(now) + 'T' + hhmm.slice(0, 2) + ':00');
    const dot = $('now');
    if (i < 0) {
        dot.setAttribute('visibility', 'hidden');
        return;
    }
    const frac = i === temps.length - 1 ? 0 : Number(hhmm.slice(-2)) / 60;
    dot.removeAttribute('visibility');
    dot.setAttribute('cx', x(i + frac));
    dot.setAttribute('cy', y(temps[i] + frac * ((temps[i + 1] ?? temps[i]) - temps[i])));
}
