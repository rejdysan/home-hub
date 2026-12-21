# Home Hub interfaces

The default base URL is `http://127.0.0.1:8000`. All routes, including photo files and WebSockets, use the same [access checks](deployment.md#access). API keys and provider credentials stay on the server.

| Method and path | Result |
| --- | --- |
| `GET /` | Dashboard. Add `?kiosk=1` for a hands-free wall display or `?kiosk=0` for interactive controls |
| `GET /diagnostics` | Separate diagnostics screen |
| `GET /health` | 200 when MQTT is connected, 503 otherwise. Includes network status and display count |
| `GET /api/config` | Mode start times and rotation periods in milliseconds |
| `GET /api/diagnostics` | Mode, uptime, recent host samples, process groups, interfaces, feed status, device ages, photo cache size and progress and recent failures |
| `GET /api/photos/next` | Photo metadata including `url` and `backdrop`, or `photo: null` with `loaded`, `ready` and `pending` |
| `GET /photos/{name}` | Display JPEG or blurred JPEG for a known cache ID, otherwise 404 |
| `WS /ws` | Same-origin, server-to-browser updates |

## WebSocket

The first JSON object has `type` equal to `initial`. It contains `sensors` as an array, `sensor_status` keyed by name, `feeds` keyed by source and the available `health`, `metrics`, `weather`, `transport`, `todoist`, `nameday`, `calendar` and `nhl` snapshots. A source may be absent until its first success.

Later messages use `type` and `data`. Replace the matching snapshot for all topics except `sensors`. Merge reading deltas by `(sensor, prop)`. An idle connection gets a `heartbeat` after 30 seconds. The server allows ten simultaneous clients and limits individual sends to five seconds.

```json
{"type":"sensors","data":[{"sensor":"balcony","prop":"temperature","temp":0.0,"ts":"2026-01-15T08:30:00+00:00"}]}
```

The server keeps only the latest reading per sensor and property in memory. It batches changed values over 250 ms. Reconnecting clients receive these values in their initial snapshot. A service restart clears the readings until MQTT delivers new messages. Sensor availability updates on online/offline transitions. Diagnostics supply current ages. Source metadata includes `status`, last successful Unix time, elapsed milliseconds and the active interval when applicable. Status values include `ready`, `partial`, `paused`, `disabled` and `error`.

The `metrics` topic reports whole percentages for total CPU, RAM and root filesystem usage and whole degrees Celsius for CPU temperature. A missing or null value means unavailable. The server sends a new snapshot only when a displayed reading changes.

```json
{"type":"metrics","data":{"cpu":25,"cpu_temp":52,"ram_pct":25,"disk_pct":16}}
```

Departure groups are `malesicka` and `olgy`. Each row includes the line, direction, delay and an absolute Unix departure time when known. Calendar events carry ISO instants or local date strings for all-day entries. A calendar end is exclusive.

## Sensor messages

Publish one numeric value to `pico/{property}/{room}`. Use `bedroom`, `livingroom` or `balcony` for the three displayed rooms. Property names are lowercase. The server accepts signed decimal numbers and the older firmware suffixes.

| Property | Unit | Accepted range |
| --- | --- | --- |
| `temperature` | °C | −50 to 100 |
| `humidity` | % | 0 to 100 |
| `pressure` | hPa | 800 to 1200 |

The broker subscription is `pico/+/+`. Invalid topic shapes, unexpected properties, nonfinite values, out-of-range readings and payloads over 64 bytes are discarded. See [Pico installation](iot-devices/setup.md).
