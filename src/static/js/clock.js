import { $, text, clock, dayLabel, dateKey } from './constants.js';

export function updateClock(now) {
    text($('clock-time'), clock.format(now));
    text($('clock-date'), dayLabel.format(now));
    return dateKey(now);
}
