// Run with Playwright installed. All requests, including WebSocket traffic, stay in the fixture.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const base = 'http://localhost:8000';
const root = path.resolve(__dirname, '../src/static');

function fixture(now) {
    const days = Array.from({ length: 7 }, (_, i) => '2026-12-' + (21 + i));
    const time = Array.from(
        { length: 24 },
        (_, i) => new Date(now - 7200000 + i * 3600000 + 3600000).toISOString().slice(0, 13) + ':00',
    );
    const temps = [3, 3, 4, 5, 6, 6, 7, 8, 7, 6, 6, 5, 4, 3, 2, 2, 1, 1, 2, 2, 2, 3, 4, 4];
    const buses = (line) =>
        [1, 6, 12, 17, 23].map((n, i) => ({
            line: line === '146' && i % 2 ? '155' : line,
            departure: now / 1000 + n * 60,
            delay_seconds: i === 1 ? 120 : 0,
            direction: line === '146' ? 'Želivského' : 'Florenc',
        }));
    const team = (name, abbrev, score) => ({ name, abbrev, score });
    const games = [
        ['Bruins', 'BOS', 'Rangers', 'NYR'],
        ['Ducks', 'ANA', 'Sharks', 'SJS'],
        ['Kings', 'LAK', 'Oilers', 'EDM'],
        ['Wild', 'MIN', 'Devils', 'NJD'],
    ].map(([a, b, c, d], i) => ({
        state: 'FINAL',
        away: team(a, b, i + 2),
        home: team(c, d, i + 1),
        decider: 'A. Player',
        decider_when: 'P3 12:15',
    }));
    return {
        type: 'initial',
        health: { mqtt: true, network: true },
        metrics: { cpu: 25, cpu_temp: 52, ram_pct: 25, disk_pct: 16 },
        nameday: 'Bohdan',
        sensors: [
            ['bedroom', 21.4],
            ['livingroom', 22.1],
            ['balcony', 0],
        ]
            .map(([sensor, temp]) => ({ sensor, prop: 'temperature', temp }))
            .concat([
                { sensor: 'balcony', prop: 'humidity', temp: 70 },
                { sensor: 'balcony', prop: 'pressure', temp: 1014 },
            ]),
        sensor_status: Object.fromEntries(
            ['bedroom', 'livingroom', 'balcony'].map((n) => [n, { online: true }]),
        ),
        feeds: Object.fromEntries(
            ['weather', 'calendar', 'transport', 'nhl', 'todoist'].map((n) => [
                n,
                { status: 'ready', success: now / 1000, interval: 600 },
            ]),
        ),
        calendar: {
            events: [
                [2, 10, 'Coffee with Lea'],
                [7, 17, 'Piano lesson'],
                [9, 15, 'Train to Brno'],
                [11, 14, 'Holiday market'],
                [15, 16, 'School concert'],
                [18, 12, 'Lunch with Tom'],
                [21, 10, 'Team planning'],
                [21, 12, 'Lunch with Alex'],
                [21, 16, 'Gym'],
                [21, 19, 'Dinner at home'],
                [22, 10, 'Dentist'],
                [23, 15, 'Pick up the tree'],
                [24, 17, 'Christmas dinner'],
                [25, 11, 'Family brunch'],
                [26, 13, 'Visit Grandma'],
                [27, 10, 'Walk by the river'],
                [29, 16, 'Skating'],
                [31, 20, 'New Year’s Eve'],
            ].map(([day, hour, summary], i) => ({
                summary,
                calendar_name: i % 2 ? 'Family' : 'Personal',
                calendar_color: i % 2 ? '#75e4c4' : '#aba5ff',
                start: '2026-12-' + String(day).padStart(2, '0') + 'T' + hour + ':30+01:00',
                end: '2026-12-' + String(day).padStart(2, '0') + 'T' + (hour + 1) + ':30+01:00',
            })),
        },
        todoist: {
            projects: ['Groceries', 'Household'].map((name, i) => ({
                id: String(i),
                name,
                tasks: (i
                    ? ['Water the plants', 'Book train tickets']
                    : ['Bread and milk', 'Olive oil', 'Coffee']
                ).map((content) => ({ content })),
            })),
        },
        weather: {
            temp: 4,
            feels: 1,
            desc: 'Clear sky',
            code: 0,
            is_day: true,
            hum: 72,
            pres: 1014,
            wind: 12,
            uv: 2,
            vis: 10,
            cloud: 5,
            hourly: { time, temperature_2m: temps, apparent_temperature: temps.map((n) => n - 2) },
            forecast: {
                time: days,
                temperature_2m_max: [8, 5, 4, 3, 2, 4, 5],
                temperature_2m_min: [1, -1, 0, 1, -1, -2, 0],
                weather_code: [0, 2, 61, 3, 71, 0, 2],
            },
        },
        transport: { malesicka: buses('146'), olgy: buses('133') },
        nhl: {
            season: '20262027',
            phase: 'regular',
            results_date: '2026-12-20',
            results: games,
            upcoming: games,
            upcoming_date: '2026-12-21',
        },
    };
}

(async () => {
    const browser = await chromium.launch({ headless: true });
    try {
        for (const [width, height] of [
            [1920, 1080],
            [1280, 720],
            [3840, 2160],
            [390, 844],
        ]) {
            const page = await browser.newPage({ viewport: { width, height }, timezoneId: 'Europe/Prague' });
            const errors = [],
                photos = [];
            let diagnosticsRequests = 0;
            page.on('pageerror', (err) => errors.push(err.message));
            const now = Date.parse('2026-12-21T07:00:00+01:00');
            await page.clock.install({ time: new Date(now - 1000) });
            await page.clock.pauseAt(new Date(now));
            let socket;
            await page.routeWebSocket('**/ws', (ws) => {
                socket = ws;
                ws.send(JSON.stringify(fixture(now)));
            });
            await page.route('**/*', (route) => {
                const url = new URL(route.request().url());
                if (process.env.HUB_PREVIEWS && url.origin === 'https://assets.nhle.com') {
                    const asset = path.join(process.env.HUB_PREVIEWS, path.basename(url.pathname));
                    if (fs.existsSync(asset) && asset.endsWith('_dark.svg'))
                        return route.fulfill({ path: asset });
                }
                if (url.origin !== base) return route.abort();
                const file = url.pathname;
                if (file === '/diagnostics')
                    return route.fulfill({ path: path.join(root, 'diagnostics.html') });
                if (file === '/api/diagnostics') {
                    diagnosticsRequests++;
                    const initial = fixture(now);
                    return route.fulfill({
                        json: {
                            mode: 'day',
                            uptime: 3600,
                            clients: 1,
                            health: initial.health,
                            sensors: {
                                bedroom: { online: true, seconds_ago: 4 },
                                balcony: { online: true, seconds_ago: 8 },
                                livingroom: { online: true, seconds_ago: 2 },
                            },
                            interfaces: ['wlan0'],
                            feeds: initial.feeds,
                            photos: { ready: 120, pending: 0, bytes: 32000000 },
                            processes: [
                                { name: 'Chromium', count: 8, cpu: 15, rss: 335544320 },
                                { name: 'Python', count: 1, cpu: 1.2, rss: 94371840 },
                            ],
                            errors: [],
                            history: Array.from({ length: 75 }, (_, n) => ({
                                cpu: 22 + Math.round(3 * Math.sin(n / 6)) + (n % 13 ? 0 : 15),
                                cpu_temp: 49 + Math.round(3 * Math.sin(n / 10)),
                                python: 1.2,
                                ram_used: 2,
                                ram_total: 8,
                                disk_used: 10,
                                disk_total: 64,
                                net_recv: 18,
                                net_sent: 1,
                            })),
                        },
                    });
                }
                if (file === '/api/config') return route.fulfill({ json: {} });
                if (file === '/api/photos/next') {
                    photos.push(file);
                    return route.fulfill({
                        json: {
                            loaded: true,
                            photo: {
                                width: 800,
                                height: 520,
                                url: '/static/landscape.svg',
                                backdrop: '/static/landscape.svg',
                                album: 'Mountain retreat',
                                taken: '2025-03-15',
                            },
                        },
                    });
                }
                return route.fulfill({
                    path: path.join(root, file === '/' ? 'index.html' : file.replace('/static/', '')),
                });
            });
            await page.goto(base);
            await page.waitForSelector('#bedroom:not(.offline) strong', { timeout: 4000 });
            for (const [mode, hour] of [
                ['morning', 7],
                ['day', 10],
                ['night', 23],
            ]) {
                if (hour !== 7) {
                    await page.clock.setSystemTime(new Date(now + (hour - 7) * 3600000));
                    await page.evaluate(() => window.dispatchEvent(new Event('pageshow')));
                }
                await page.waitForSelector('body[data-mode="' + mode + '"]', { timeout: 4000 });
                assert.equal(await page.locator('#clock-time').textContent(), String(hour).padStart(2, '0') + ':00');
                if (mode === 'day') {
                    socket.send(JSON.stringify(fixture(now + 10800000)));
                    await page.waitForSelector('.photo-layer.is-front', { timeout: 5000 });
                    await page.clock.fastForward(2500);
                    assert.equal(await page.locator('#photo-status').isVisible(), false);
                    await page.waitForSelector('.bus:not([hidden])', { timeout: 3000 });
                }
                assert.equal(await page.locator('iframe').count(), 0);
                assert.equal(await page.locator('.metrics').isVisible(), mode !== 'night');
                assert.deepEqual(await page.locator('.metrics dd').allTextContents(), [
                    '25%',
                    '52°C',
                    '25%',
                    '16%',
                ]);
                assert.equal(await page.locator('#balcony strong').textContent(), '0.0°');
                if (mode === 'morning') {
                    assert.equal(photos.length, 0);
                    assert.equal(await page.locator('body').getAttribute('data-calendar'), 'month');
                    assert.equal(await page.locator('.day').count(), 35);
                    assert.equal(await page.locator('.day.today .day-number small').textContent(), '+2');
                    await page.locator('.day.today').dispatchEvent('click');
                    assert.equal(await page.locator('#selected-events .event').count(), 4);
                    if (process.env.HUB_PREVIEWS && width === 1920)
                        await page.screenshot({ path: path.join(process.env.HUB_PREVIEWS, 'events.png') });
                    await page.locator('#close-day').dispatchEvent('click');
                    await page.locator('[data-layout="week"]').dispatchEvent('click');
                    assert.equal(await page.locator('.countdown').first().textContent(), '1 min');
                    assert.equal(await page.locator('.week .agenda-day').count(), 7);
                    await page.locator('.week .agenda-day').first().dispatchEvent('click');
                    assert.equal(await page.locator('#selected-events .event').count(), 4);
                    await page.locator('#close-day').dispatchEvent('click');
                    await page.locator('#switch-view').dispatchEvent('click');
                    if (process.env.HUB_PREVIEWS)
                        await page.screenshot({
                            path: path.join(process.env.HUB_PREVIEWS, 'month' + width + '.png'),
                        });
                    assert.equal(await page.locator('.day').count(), 42);
                    await page.locator('#switch-view').dispatchEvent('click');
                }
                if (mode === 'night') {
                    assert.equal(await page.locator('main').isVisible(), false);
                    const before = photos.length;
                    socket.send(
                        JSON.stringify({
                            type: 'sensors',
                            data: [{ sensor: 'bedroom', prop: 'temperature', temp: 25 }],
                        }),
                    );
                    await page.clock.fastForward(120000);
                    assert.equal(photos.length, before);
                    assert.equal(await page.locator('#bedroom strong').textContent(), '21.4°');
                }
                const report = await page.evaluate(() => ({
                    width: document.body.scrollWidth,
                    clipped: [
                        ...document.querySelectorAll(
                            'section,#weather-body,.stops,.bus,.nhl-body,.nhl-view,.nhl-ld-list,.conditions,.week,.mast,.rooms',
                        ),
                    ]
                        .filter(
                            (el) =>
                                el.clientHeight &&
                                (el.scrollWidth > el.clientWidth + 2 ||
                                    el.scrollHeight > el.clientHeight + 2),
                        )
                        .map((el) => [
                            el.id || el.className,
                            el.scrollWidth - el.clientWidth,
                            el.scrollHeight - el.clientHeight,
                        ]),
                    loops: document
                        .getAnimations()
                        .filter((a) => a.effect.getTiming().iterations === Infinity).length,
                }));
                console.log(width, mode, report);
                assert.equal(report.loops, 0);
                assert.deepEqual(report.clipped, []);
                assert.ok(report.width <= width + 1);
                if (process.env.HUB_PREVIEWS)
                    await page.screenshot({
                        path: path.join(process.env.HUB_PREVIEWS, mode + width + '.png'),
                        animations: 'disabled',
                        fullPage: true,
                    });
                if (mode !== 'night') {
                    for (const choice of ['month', 'wide', 'week']) {
                        await page.locator('[data-layout="' + choice + '"]').dispatchEvent('click');
                        assert.equal(
                            await page.evaluate(() => localStorage.getItem('calendarLayout')),
                            choice,
                        );
                        if (choice === 'week') continue;
                        assert.equal(await page.locator('.day').count(), 35);
                        const clipped = await page.evaluate(() =>
                            [
                                ...document.querySelectorAll(
                                    '.day,.heading,.stops,.bus,.nhl-view,#weather-body,section',
                                ),
                            ]
                                .filter(
                                    (el) =>
                                        el.clientHeight &&
                                        (el.scrollWidth > el.clientWidth + 2 ||
                                            el.scrollHeight > el.clientHeight + 2),
                                )
                                .map((el) => [
                                    el.className,
                                    el.scrollWidth - el.clientWidth,
                                    el.scrollHeight - el.clientHeight,
                                ]),
                        );
                        assert.deepEqual(
                            clipped,
                            [],
                            mode + ' ' + choice + ' ' + width + ' ' + JSON.stringify(clipped.slice(0, 3)),
                        );
                        if (process.env.HUB_PREVIEWS)
                            await page.screenshot({
                                path: path.join(
                                    process.env.HUB_PREVIEWS,
                                    mode + '-' + choice + width + '.png',
                                ),
                                animations: 'disabled',
                                fullPage: true,
                            });
                    }
                }
                if (mode === 'day') {
                    assert.ok(
                        await page.locator('.nhl-brand').evaluate((el) => el.complete && el.naturalWidth > 0),
                    );
                    await page.locator('[data-layout="month"]').dispatchEvent('click');
                    const sample = fixture(now + 10800000);
                    const teams = sample.nhl.results.flatMap((game) => [game.away, game.home]);
                    const standings = teams.map((team, i) => ({
                        ...team,
                        conference: 'Eastern',
                        division: 'Atlantic',
                        division_rank: i + 1,
                        games_played: 32,
                        wins: 23 - i,
                        losses: 7 + i,
                        ot_losses: 2,
                        points: 48 - 2 * i,
                        streak: 'W2',
                        l10: '7-2-1',
                    }));
                    const leaders = teams.map((t, i) => ({
                        first_name: 'A',
                        last_name: 'Player ' + (i + 1),
                        value: 32 - i,
                        team: t.abbrev,
                        headshot: '/static/nhl.svg',
                        position: 'C',
                    }));
                    const examples = [
                        ['standings', { standings }],
                        [
                            'leaders',
                            {
                                skater_leaders: ['Goals', 'Points', 'Assists'].map((label) => ({
                                    category: 'goals',
                                    label,
                                    leaders,
                                })),
                            },
                        ],
                        [
                            'bracket',
                            {
                                phase: 'playoffs',
                                bracket: {
                                    stage: 1,
                                    series: Array.from('ABCDEFGH', (letter, i) => ({
                                        letter,
                                        round: 1,
                                        top: { ...teams[i], wins: 2 },
                                        bottom: { ...teams[(i + 1) % 8], wins: 1 },
                                        needed_to_win: 4,
                                    })),
                                },
                            },
                        ],
                    ];
                    for (const [name, fields] of examples) {
                        socket.send(
                            JSON.stringify({
                                type: 'nhl',
                                data: { season: '20262027', phase: 'regular', ...fields },
                            }),
                        );
                        await page.waitForSelector('.nhl-view-' + name, { timeout: 2000 });
                        const clipping = await page
                            .locator('.nhl-view')
                            .evaluate((el) => [
                                el.scrollWidth - el.clientWidth,
                                el.scrollHeight - el.clientHeight,
                            ]);
                        assert.ok(
                            clipping.every((n) => n <= 2),
                            name + ' overflow ' + clipping,
                        );
                        if (process.env.HUB_PREVIEWS && width === 1920 && name === 'standings') {
                            await page.screenshot({
                                path: path.join(process.env.HUB_PREVIEWS, 'standings.png'),
                                animations: 'disabled',
                            });
                        }
                        if (process.env.HUB_PREVIEWS && width >= 1280 && width <= 1920)
                            await page.locator('#nhl-rect').screenshot({
                                path: path.join(process.env.HUB_PREVIEWS, name + width + '.png'),
                                animations: 'disabled',
                            });
                    }
                    await page.locator('[data-layout="week"]').dispatchEvent('click');
                    const crowded = Array.from({ length: 7 }, (_, i) =>
                        Array.from({ length: 12 }, (_, j) => ({
                            start: '2026-12-' + (21 + i) + 'T10:00+01:00',
                            end: '2026-12-' + (21 + i) + 'T19:00+01:00',
                            calendar_name: 'Family',
                            summary: 'Long meeting ' + j + ' '.repeat(2) + 'x'.repeat(90),
                        })),
                    ).flat();
                    socket.send(
                        JSON.stringify({
                            type: 'calendar',
                            data: { events: [...crowded, ...sample.calendar.events] },
                        }),
                    );
                    await page.waitForSelector('.week .more', { timeout: 2000 });
                    assert.ok(
                        await page.evaluate(
                            () =>
                                document.querySelector('.week .agenda-day:last-child').getBoundingClientRect()
                                    .bottom <=
                                document.querySelector('#calendar').getBoundingClientRect().bottom,
                        ),
                    );
                }
            }
            if (width >= 1280) {
                await page.clock.setSystemTime(new Date(now));
                await page.evaluate(() => localStorage.setItem('calendarLayout', 'wide'));
                await page.goto(base + '/?kiosk=1');
                await page.waitForSelector('.upcoming-event', { timeout: 3000 });
                assert.equal(await page.locator('body').getAttribute('data-calendar'), 'month');
                assert.equal(await page.evaluate(() => localStorage.getItem('calendarLayout')), 'wide');
                assert.equal(await page.locator('button:visible, a[href]:visible, dialog[open]').count(), 0);
                assert.equal(await page.locator('.day').count(), 35);
                assert.equal(
                    await page.locator('.upcoming-event .event-detail strong').textContent(),
                    'Team planning',
                );
                assert.match(await page.locator('.day.today').textContent(), /Lunch with Alex/);
                const capture = async (name) => {
                    const cut = await page.evaluate(() =>
                        [
                            ...document.querySelectorAll(
                                'main,section,.mast,#clock-date,.rooms,.metrics dd,.heading,.month,.day,.upcoming-event,.task-scroll,.stops,.bus,.nhl-view',
                            ),
                        ]
                            .filter(
                                (el) =>
                                    el.clientHeight &&
                                    (el.scrollWidth > el.clientWidth + 2 ||
                                        el.scrollHeight > el.clientHeight + 2),
                            )
                            .map((el) => [
                                el.id || el.className,
                                el.scrollWidth - el.clientWidth,
                                el.scrollHeight - el.clientHeight,
                            ]),
                    );
                    assert.deepEqual(cut, [], name + ' ' + width + ' ' + JSON.stringify(cut.slice(0, 4)));
                    if (process.env.HUB_PREVIEWS)
                        await page.screenshot({
                            path: path.join(process.env.HUB_PREVIEWS, 'wall-' + name + width + '.png'),
                            animations: 'disabled',
                        });
                };
                const readings = page.locator('.metrics dd');
                assert.equal(await page.locator('.metrics').isVisible(), true);
                assert.deepEqual(await readings.allTextContents(), ['25%', '52°C', '25%', '16%']);
                await capture('morning');
                const roomPosition = await page.locator('.rooms').boundingBox();
                const metrics = (data) => socket.send(JSON.stringify({ type: 'metrics', data }));
                metrics({ cpu: 0, cpu_temp: null, ram_pct: 100, disk_pct: 0 });
                await page.waitForSelector('#ram:text-is("100%")', { timeout: 2000 });
                assert.deepEqual(await readings.allTextContents(), ['0%', '—', '100%', '0%']);
                assert.deepEqual(await page.locator('.rooms').boundingBox(), roomPosition);
                metrics(fixture(now).metrics);
                await page.waitForSelector('#cpu-temp:text-is("52°C")', { timeout: 2000 });
                const tasks = [
                    'Fresh sourdough from the bakery by the tram stop',
                    'Milk',
                    'Coffee beans',
                    'Olive oil',
                    'Rice',
                    'Carrots',
                    'Tomatoes',
                    'Spinach',
                    'Eggs',
                    'Almonds',
                    'Tea',
                    'Cheese',
                    'Apples',
                    'Dishwasher tablets',
                    'Brown sugar',
                    'Yoghurt',
                    'Chocolate',
                    'Basil',
                    'Flour',
                    'Pasta',
                    'Lemons',
                    'Cinnamon',
                    'Oats',
                    'Butter',
                ].map((content) => ({ content }));
                const lists = fixture(now).todoist;
                lists.projects[0].tasks = tasks;
                socket.send(JSON.stringify({ type: 'todoist', data: lists }));
                await page.waitForSelector('.project .task[hidden]', { state: 'attached', timeout: 3000 });
                const firstPage = await page.locator('.project').first().innerText();
                await page.clock.fastForward(15010);
                assert.notEqual(await page.locator('.project').first().innerText(), firstPage);
                assert.equal(
                    await page.locator('.upcoming-event .event-detail strong').textContent(),
                    'Lunch with Alex',
                );
                assert.match(await page.locator('.day.today').textContent(), /Dinner at home/);
                await capture('overflow');
                const seen = new Set();
                for (let pageIndex = 0; pageIndex < 24; pageIndex++) {
                    for (const value of await page
                        .locator('.project:first-child .task:visible')
                        .allTextContents())
                        seen.add(value);
                    if (seen.size === tasks.length) break;
                    socket.send(JSON.stringify({ type: 'heartbeat' }));
                    await page.clock.fastForward(15010);
                }
                assert.equal(seen.size, tasks.length);
                await page.clock.setSystemTime(new Date(now + 10800000));
                await page.evaluate(() => window.dispatchEvent(new Event('pageshow')));
                socket.send(JSON.stringify(fixture(now + 10800000)));
                await page.waitForSelector('.photo-layer.is-front', { timeout: 4000 });
                await page.waitForSelector('.bus:not([hidden])', { timeout: 3000 });
                await page.clock.fastForward(2500);
                await capture('day');
                const oldTasks = await page.locator('#task-lists').innerHTML();
                await page.clock.fastForward(15010);
                assert.equal(await page.locator('#task-lists').innerHTML(), oldTasks);
                await capture('detail');
                await page.clock.setSystemTime(new Date(now + 16 * 3600000));
                await page.evaluate(() => window.dispatchEvent(new Event('pageshow')));
                const frozen = await page.locator('#calendar-body').innerHTML();
                metrics({ cpu: 99, cpu_temp: 60, ram_pct: 44, disk_pct: 17 });
                await page.clock.fastForward(30000);
                assert.equal(await page.locator('#calendar-body').innerHTML(), frozen);
                assert.equal(await page.locator('main').isVisible(), false);
                assert.equal(await page.locator('.metrics').isVisible(), false);
                assert.equal(await page.locator('#cpu').textContent(), '25%');
                // A six-week month still needs room for two timed entries and the larger detail row.
                const marchTime = Date.parse('2026-03-01T07:00:00+01:00');
                await page.clock.setSystemTime(new Date(marchTime));
                await page.evaluate(() => window.dispatchEvent(new Event('pageshow')));
                const march = fixture(marchTime);
                march.calendar.events = march.calendar.events
                    .slice(6, 10)
                    .map((item) => ({
                        ...item,
                        start: item.start.replace('2026-12-21', '2026-03-01'),
                        end: item.end.replace('2026-12-21', '2026-03-01'),
                    }));
                socket.send(JSON.stringify(march));
                await page.waitForSelector('.day.today b', { timeout: 2000 });
                assert.equal(await page.locator('.day').count(), 42);
                await capture('six-weeks');
                await socket.close();
                await page.waitForSelector('#health:text-is("Reconnecting")', { timeout: 2000 });
                assert.deepEqual(await readings.allTextContents(), ['—', '—', '—', '—']);
                await page.clock.fastForward(1500);
                await page.waitForSelector('#health:text-is("Home online")', { timeout: 2000 });
                assert.deepEqual(await readings.allTextContents(), ['25%', '52°C', '25%', '16%']);
                console.log(width, 'hands-free calendar, task pagination and night pause OK');
            }
            assert.equal(diagnosticsRequests, 0);
            if (width === 1920) {
                await page.clock.setSystemTime(new Date(now + 10800000));
                await page.goto(base + '/diagnostics');
                await page.waitForSelector('#diagnostics section', { timeout: 3000 });
                assert.match(await page.locator('#diagnostics').innerText(), /Photo library/);
                assert.doesNotMatch(await page.locator('#diagnostics').innerText(), /Database|Retention/);
                if (process.env.HUB_PREVIEWS)
                    await page.screenshot({
                        path: path.join(process.env.HUB_PREVIEWS, 'diagnostics.png'),
                        fullPage: true,
                    });

                // A failed tile import must not freeze a cold night start on the HTML placeholder.
                await page.clock.setSystemTime(new Date('2026-12-21T23:59:30+01:00'));
                await page.route('**/static/js/nhl.js', (route) => route.abort());
                await page.goto(base + '/?kiosk=1');
                assert.equal(await page.locator('#clock-time').innerText(), '23:59');
                assert.equal(await page.locator('#clock-date').innerText(), 'Monday 21 December');
                await page.clock.fastForward(31000);
                assert.equal(await page.locator('#clock-time').innerText(), '00:00');
                assert.equal(await page.locator('#clock-date').innerText(), 'Tuesday 22 December');
                assert.equal(await page.locator('main').isVisible(), false);
            }
            assert.deepEqual(errors.slice(0, 5), []);
            await page.close();
        }
    } finally {
        await browser.close();
    }
})().catch((err) => {
    console.error(err);
    process.exitCode = 1;
});
