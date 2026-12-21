# Operating Home Hub

The dashboard follows Europe/Prague time. The three mode boundaries in `.env` are local 24-hour times. Morning and day share the same header and calendar. The two central tiles change automatically. Night leaves the clock and date visible while the Pi keeps the latest readings in memory. A service restart clears them until the sensors report again.

## Wall display

The Pi launcher opens `/?kiosk=1`. The month stays in the left column. A date with more than two events cycles through pairs every 15 seconds. The line below the grid shows larger details for the remaining events on the next date with plans, starting with today. The two counters refer to the pages in a date and the individual events in the detail line. Each long task list advances separately. Night mode stops all these rotations.

## Interactive dashboard

Open `/?kiosk=0` in a browser to use the controls. From another computer, use the [existing access options](deployment.md#access). The wall display needs no mouse or touch input.

- **Week** reserves one row per day, starting today. It shows upcoming entries and adds more lines to busy days. Later dates through the end of the month appear below. Select a date with a plus count to see the rest.
- **Month** is the default. It fits a monthly calendar in the left column. **Wide** gives the calendar more room on a landscape display. Both show timed and all-day events. Long names may wrap or shorten in the grid.
- Expand the calendar for a larger month. Escape returns to the dashboard. The compact layout choice persists in the current browser profile.
- Task lists are read-only. Check items off in Todoist. Photos and hockey pages rotate during day mode.
- A stale source retains the last useful result. A faded sensor has stopped reporting, or its connection is down. Zero is a valid temperature. A missing reading displays a dash.

## Troubleshooting

Open `/diagnostics` directly or select the status indicator in the interactive browser. The dashboard link returns to normal use. Compare the host CPU graph and the Home Hub process share. The process list on the first request can show zeros until the next sample. Check network interfaces, MQTT, sensor ages, storage usage and source refresh times. Recent failures are kept in memory and disappear at restart.

If the page is blank, check `systemctl status homehub` and `journalctl -u homehub -n 50`. If a tile is empty, check its credentials and status. If the time is wrong, check clock synchronization on the Pi. [Deployment](deployment.md) covers browser startup and CPU measurement.
