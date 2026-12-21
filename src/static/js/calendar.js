import { $, node, text, clock, dateKey, offset, atNoon, format, shortDay, dayLabel } from './constants.js';
import { isKiosk, rotatePages } from './kiosk.js';

let pageTimer;
const monthTitle = format({ month: 'long', year: 'numeric' });
const monthName = format({ month: 'long' });
const layouts = ['week', 'month', 'wide'];
let layout = 'month';
if (!isKiosk) {
    try {
        const saved = localStorage.getItem('calendarLayout');
        if (layouts.includes(saved)) layout = saved;
    } catch {}
}
const shortMonth = format({ month: 'short' });
const eventColors = [
    '#7986cb',
    '#33b679',
    '#8e24aa',
    '#e67c73',
    '#f6bf26',
    '#f4511e',
    '#039be5',
    '#616161',
    '#3f51b5',
    '#0b8043',
    '#d50000',
];
let lastData,
    lastDate,
    nextChange = 0,
    expanded = false,
    selected;
let byDate = new Map();

export function eventRange(e) {
    if (e.all_day) return [e.start.slice(0, 10), e.end.slice(0, 10)];
    // Google Calendar returns exclusive end dates. Midnight belongs to the previous day.
    return [dateKey(new Date(e.start)), offset(dateKey(new Date(Date.parse(e.end) - 1)), 1)];
}

function color(e) {
    return eventColors[Number(e.color_id) - 1] || e.calendar_color || '#81baff';
}

function label(e, day) {
    return e.all_day ? 'All day' : day > e.from ? 'Ongoing' : clock.format(new Date(e.start));
}

function eventRow(e, day, details = false) {
    const row = node('span', 'event');
    const title = node('span', 'event-detail');
    title.append(node('strong', '', e.summary));
    if (details) title.append(node('small', '', e.calendar_name));
    row.append(node('span', 'event-time', label(e, day)), title);
    row.style.setProperty('--calendar', color(e));
    row.classList.toggle(
        'active',
        !e.all_day && Date.parse(e.start) <= Date.now() && Date.parse(e.end) > Date.now(),
    );
    return row;
}

function openDay(day) {
    selected = day;
    text($('selected-date'), dayLabel.format(atNoon(day)));
    const group = byDate.get(day) || [];
    $('selected-events').replaceChildren(
        ...(group.length ? group.map((e) => eventRow(e, day, true)) : [node('p', 'empty', 'No events')]),
    );
    if (!$('day-events').open) $('day-events').showModal();
}

function dateButton(day, cls) {
    const button = node('button', cls);
    button.setAttribute('aria-label', dayLabel.format(atNoon(day)));
    button.addEventListener('click', () => openDay(day));
    return button;
}

function monthEntry(e, day) {
    const name = node('b');
    name.style.setProperty('--calendar', color(e));
    if (!isKiosk) name.title = label(e, day) + ' ' + e.summary;
    if (!e.all_day) name.append(node('time', '', label(e, day)));
    name.append(node('span', '', e.summary));
    return name;
}

// Show the next occupied date in larger type, including every remaining
// appointment on that date. Keep the full month in view throughout.
function upcoming(today, pagers) {
    const now = Date.now();
    const next = [...byDate.keys()].filter((day) => day >= today).sort();
    for (const day of next) {
        const events = byDate.get(day).filter((e) => e.all_day || Date.parse(e.end) > now);
        if (!events.length) continue;
        const row = node('div', 'upcoming-event');
        const date = node('div', 'upcoming-date');
        const when = node('strong');
        date.append(
            node(
                'small',
                '',
                day === today
                    ? 'Today'
                    : shortDay.format(atNoon(day)) +
                          ' ' +
                          Number(day.slice(-2)) +
                          ' ' +
                          shortMonth.format(atNoon(day)),
            ),
            when,
        );
        const info = node('div', 'event-detail');
        const title = node('strong');
        const source = node('small');
        info.append(title, source);
        const position = node('small', 'position');
        row.append(date, info, position);
        pagers.push({
            count: events.length,
            show(i) {
                const event = events[i];
                row.style.setProperty('--calendar', color(event));
                text(when, label(event, day));
                text(title, event.summary);
                text(source, event.calendar_name || '');
                text(position, events.length > 1 ? i + 1 + ' / ' + events.length : '');
            },
        });
        return row;
    }
}

function month(today) {
    const pagers = [];
    const first = today.slice(0, 8) + '01';
    const start = offset(first, -((atNoon(first).getUTCDay() + 6) % 7));
    const grid = node('div', 'month');
    for (let i = 0; i < 7; i++) grid.append(node('small', '', shortDay.format(atNoon(offset(start, i)))));
    const daysInMonth = new Date(Date.UTC(+today.slice(0, 4), +today.slice(5, 7), 0)).getUTCDate();
    const weeks = expanded ? 6 : Math.ceil((((atNoon(first).getUTCDay() + 6) % 7) + daysInMonth) / 7);
    grid.style.setProperty('--weeks', weeks);
    for (let i = 0; i < weeks * 7; i++) {
        const day = offset(start, i);
        const cell = isKiosk ? node('div', 'day') : dateButton(day, 'day');
        cell.classList.toggle('past', day < today);
        cell.classList.toggle('other', day.slice(0, 7) !== today.slice(0, 7));
        cell.classList.toggle('today', day === today);
        const group = byDate.get(day) || [];
        const number = node('span', 'day-number', Number(day.slice(-2)));
        cell.append(number);
        if (isKiosk && group.length > 2) {
            const count = Math.ceil(group.length / 2);
            const position = node('small');
            number.append(position);
            pagers.push({
                count,
                show(i) {
                    text(position, i + 1 + '/' + count);
                    cell.replaceChildren(
                        number,
                        ...group.slice(2 * i, 2 * i + 2).map((e) => monthEntry(e, day)),
                    );
                },
            });
        } else {
            if (group.length > 2) number.append(node('small', '', '+' + (group.length - 2)));
            for (const e of group.slice(0, 2)) cell.append(monthEntry(e, day));
        }
        grid.append(cell);
    }
    if (!isKiosk) return [grid];
    const detail = upcoming(today, pagers);
    clearInterval(pageTimer);
    pageTimer = rotatePages(pagers);
    return detail ? [grid, detail] : [grid];
}

function agendaDay({ day, events, count }, today) {
    const row = dateButton(day, 'agenda-day');
    const stamp = atNoon(day);
    const date = node('span', 'stamp');
    date.append(node('b', '', Number(day.slice(-2))), node('small', '', shortDay.format(stamp)));
    if (day.slice(0, 7) !== today.slice(0, 7)) date.append(node('small', '', shortMonth.format(stamp)));
    row.classList.toggle('today', day === today);
    const list = node('span', 'entries');
    for (const e of events.slice(0, count)) list.append(eventRow(e, day));
    if (!events.length) list.append(node('span', 'free', lastData ? 'No events' : '—'));
    row.append(date, list);
    if (events.length > count) row.append(node('span', 'more', '+' + (events.length - count)));
    return row;
}

function agenda(today) {
    const week = node('div', 'week');
    const later = node('div', 'later');
    const days = [];
    for (let i = 0; i < 31; i++) {
        const day = offset(today, i);
        if (i >= 7 && day.slice(0, 7) !== today.slice(0, 7)) break;
        const events = (byDate.get(day) || []).filter((e) => e.all_day || Date.parse(e.end) > Date.now());
        if (i < 7) days.push({ day, events, count: 1 });
        else if (events.length) later.append(agendaDay({ day, events, count: events.length }, today));
    }
    // Reserve a row for every day before giving busy days extra lines.
    let spare = later.childElementCount ? 4 : 8;
    for (let rank = 2; rank <= 9 && spare; rank++) {
        for (const item of days) {
            if (item.events.length >= rank && spare) {
                item.count++;
                spare--;
            }
        }
    }
    for (const item of days) week.append(agendaDay(item, today));
    if (!later.childElementCount) return [week];
    return [week, node('h3', 'later-title', 'Later this month'), later];
}

export function calendar(data, today, force = false) {
    if (!force && data === lastData && today === lastDate && Date.now() < nextChange) return;
    lastData = data;
    lastDate = today;
    byDate = new Map();
    nextChange = Infinity;
    const first = today.slice(0, 8) + '01';
    const start = offset(first, -((atNoon(first).getUTCDay() + 6) % 7));
    const end = offset(start, 42);
    for (const e of data?.events || []) {
        const [from, until] = eventRange(e);
        const item = { ...e, from };
        for (let d = from < start ? start : from; d < until && d < end; d = offset(d, 1)) {
            if (!byDate.has(d)) byDate.set(d, []);
            byDate.get(d).push(item);
        }
        if (!e.all_day) {
            for (const t of [Date.parse(e.start), Date.parse(e.end)]) {
                if (t > Date.now()) nextChange = Math.min(nextChange, t);
            }
        }
    }
    $('calendar').classList.toggle('expanded', expanded);
    document.body.dataset.calendar = layout;
    if (!isKiosk) {
        for (const button of document.querySelectorAll('[data-layout]')) {
            button.setAttribute('aria-pressed', String(!expanded && button.dataset.layout === layout));
        }
        const expand = $('switch-view');
        expand.title = expanded ? 'Return to dashboard' : 'Expand month';
        expand.setAttribute('aria-label', expand.title);
        expand.setAttribute('aria-expanded', String(expanded));
    }
    const showMonth = expanded || layout !== 'week';
    text(
        $('agenda-title'),
        showMonth ? (isKiosk || expanded ? monthTitle : monthName).format(atNoon(today)) : 'Next 7 days',
    );
    $('calendar-body').replaceChildren(...(showMonth ? month(today) : agenda(today)));
    if (selected && $('day-events').open) openDay(selected);
}

export function closeCalendar() {
    clearInterval(pageTimer);
    $('day-events').close();
    expanded = false;
    $('calendar').classList.remove('expanded');
}

export function bindCalendar(onResize, onExpanded) {
    document.body.dataset.calendar = layout;
    if (isKiosk) return;
    for (const button of document.querySelectorAll('[data-layout]')) {
        button.addEventListener('click', () => {
            const wasExpanded = expanded;
            const resize = layout === 'wide' || button.dataset.layout === 'wide';
            layout = button.dataset.layout;
            expanded = false;
            try {
                localStorage.setItem('calendarLayout', layout);
            } catch {}
            calendar(lastData, dateKey(new Date()), true);
            if (wasExpanded) onExpanded(false);
            else if (resize) onResize();
        });
    }
    function toggle() {
        expanded = !expanded;
        calendar(lastData, dateKey(new Date()), true);
        onExpanded(expanded);
    }
    $('switch-view').addEventListener('click', toggle);
    $('close-day').addEventListener('click', () => $('day-events').close());
    window.addEventListener('keydown', (e) => {
        if (expanded && e.key === 'Escape' && !$('day-events').open) toggle();
    });
}
