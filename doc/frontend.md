# Kiosk frontend

The server serves `src/static/index.html` and native JavaScript modules directly. No JavaScript build step is required. The panel grid fills a landscape display and reflows on narrower screens. At desktop sizes a single header uses 8.5% of the viewport height. The interactive status indicator opens `/diagnostics`.

## Hands-free display

`kiosk.js` reads `?kiosk=1` for the Pi or `?kiosk=0` for a regular interactive browser. Without a flag it checks fullscreen display mode at startup. The Pi always uses the compact month and leaves the saved browser preference unchanged. It hides buttons and the pointer, uses passive date cells and shows connection status in the header.

Calendar overflow changes in place, two events per date at a time. A larger line below the grid cycles through the remaining events on the nearest occupied date. Each Todoist list uses its actual row heights to choose page breaks. The 15-second timers only run for multiple pages or details and stop when hidden or at night.

## Interactive calendar

`calendar.js` groups events by local date. The seven-day view starts today and reserves one line per day before distributing space to busier days. It shows upcoming entries through the end of the month below the week. Selecting a date opens every event for that date, including earlier ones. The month button fits the current month in the calendar column. Wide gives the calendar 46% of the desktop grid. Both month views preview two events per date and show an overflow count.

The expand button opens all six calendar weeks within the dashboard. Escape closes the selected date, then the expanded month. The browser stores `calendarLayout` locally. The initial setting is `month`. The expanded state clears when modes change. Dates use Prague time even on a browser in another time zone.

## Rendering and idle behavior

- `clock.js` starts independently and displays Prague time and date even if a dashboard module fails to load. It schedules one timer at the next minute boundary and resynchronizes when the page becomes visible. `app.js` uses that same timer for mode changes and widget updates while visible. The client remembers the last successful schedule.
- `websocket.js` reconnects with increasing delays and jitter and closes silent connections after 75 seconds. `updates.js` merges reading changes and distinguishes a zero value from a missing one.
- `transport.js` reuses five rows per stop and derives countdowns from absolute times. A bus due in less than a minute reads “Now”. Expired departures disappear after a short grace period.
- `weather.js` reuses the chart when the hourly series is unchanged. The minute tick moves its marker. The solid line is measured or forecast temperature and the dashed line is apparent temperature.
- `photos.js` decodes the next display image before the 550 ms crossfade. The background for portrait images comes from a small server-generated JPEG. Failed or empty requests back off. The default rotation is 50 seconds.
- `nhl.js` caches rendered pages per data set and size. Day mode cycles through scores, standings, leaders and upcoming games, with a bracket during playoffs. The default interval is 25 seconds. The local shield remains available when the NHL asset service is offline.
- When the display is hidden, the photo and hockey timers stop. Night mode keeps only the clock and date on screen. Reduced-motion preferences disable transitions.

The header displays total CPU usage, Pi temperature, RAM usage and disk usage. The existing system monitor samples every 15 seconds by default during the day and caches disk usage for five minutes. It sends changed whole numbers over the shared WebSocket. A dash means the reading is unavailable, including CPU during the first sampling interval and all four readings while reconnecting.

`diagnostics.js` requests process and device details every 15 seconds while the diagnostics page is visible. The dashboard never polls that endpoint. Run the [offline Chromium checks](../README.md#tests) when changing layout or timing.
