import test from 'node:test';
import assert from 'node:assert/strict';
import { eventRange } from '../src/static/js/calendar.js';
import { dateKey, offset, defaults } from '../src/static/js/constants.js';
import { modeAt, readConfig } from '../src/static/js/kiosk.js';
import { countdown } from '../src/static/js/transport.js';
import { storeMessage, feedLabel } from '../src/static/js/updates.js';

test('local dates include the Prague offset across midnight and DST', () => {
    assert.equal(dateKey(new Date('2026-03-28T23:15:00Z')), '2026-03-29');
    assert.equal(offset('2026-03-29', 1), '2026-03-30');
    assert.equal(offset('2026-12-31', 1), '2027-01-01');
    assert.equal(offset('2024-02-28', 1), '2024-02-29');
});

test('events ending at midnight have an exclusive last date', () => {
    assert.deepEqual(eventRange({ start: '2026-03-28T20:00:00Z', end: '2026-03-29T22:00:00Z' }), [
        '2026-03-28',
        '2026-03-30',
    ]);
    assert.deepEqual(eventRange({ start: '2026-10-24', end: '2026-10-27', all_day: true }), [
        '2026-10-24',
        '2026-10-27',
    ]);
    assert.deepEqual(eventRange({ start: '2026-10-25T00:55:00Z', end: '2026-10-25T01:05:00Z' }), [
        '2026-10-25',
        '2026-10-26',
    ]);
});

test('display mode switches at each boundary and ignores invalid settings', () => {
    assert.deepEqual(
        ['05:29', '05:30', '07:59', '08:00', '21:59', '22:00'].map((t) => modeAt(t)),
        ['night', 'morning', 'morning', 'day', 'day', 'night'],
    );
    assert.equal(readConfig({ day_mode_start: '25:00' }), defaults);
    assert.equal(readConfig({ photos_tile_rotate_interval: 0 }).photos_tile_rotate_interval, 50000);
});

test('countdowns retain the difference between one minute, now, missing and expired', () => {
    assert.equal(countdown({ departure: 1060 }, 1000), '1 min');
    assert.equal(countdown({ departure: 1059 }, 1000), 'Now');
    assert.equal(countdown({ departure: 960 }, 1000), '');
    assert.equal(countdown({}, 1000), '—');
});

test('sensor deltas merge without losing zero readings or resetting other rooms', () => {
    const data = {};
    storeMessage(data, { type: 'initial', sensors: [{ sensor: 'balcony', prop: 'temperature', temp: 0 }] });
    storeMessage(data, {
        type: 'sensors',
        data: [
            { sensor: 'balcony', prop: 'humidity', temp: 65 },
            { sensor: 'Living Room', prop: 'temperature', temp: 20 },
        ],
    });
    assert.deepEqual(data.sensors.balcony, { temperature: 0, humidity: 65 });
    assert.equal(data.sensors.livingroom.temperature, 20);
    assert.match(feedLabel({ status: 'error', interval: 30, success: Date.now() / 1000 - 900 }), /^Stale/);
});
