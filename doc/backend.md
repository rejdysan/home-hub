# Backend configuration

Copy [the environment template](../.env.example) once. Process variables override `.env`. Restart the service after changes. Intervals use seconds. Use increasing `HH:MM` values for morning, day and night. `DB_CLEANUP_HOUR` is a local hour from 0 to 23.

## Sources and default periods

| Source | Morning | Day | Night |
| --- | --- | --- | --- |
| MQTT | Continuous | Continuous | Continuous |
| Offline check | 5 s | 5 s | 5 s |
| Host sample | 15 s | 15 s | 60 s |
| Departures | 20 s | 45 s | Paused |
| Todoist | 60 s | 30 min | Paused |
| Calendar | 5 min | 5 min | 30 min |
| Weather | 10 min | 10 min | 30 min |
| NHL scores | 30 min and before day mode | 5 min, 60 s live | 30 min |
| Slovak name day | 6 hours with refresh after midnight | Same | Same |
| Photo scan | 15 min to 1 hour when unchanged | Same | Same |

Use `MQTT_BROKER`, `MQTT_PORT`, `MQTT_USER` and `MQTT_PASS` for the subscriber. The dashboard marks a sensor offline after 30 seconds. Set `SENSOR_OFFLINE_TIMEOUT` above the expected publish period. See [MQTT payloads](api-reference.md#sensor-messages) and [history sampling](database.md).

The weather coordinates default to central Prague. Set `LOCATION_LATITUDE` and `LOCATION_LONGITUDE` for the household. The client draws current conditions, an hourly temperature chart and a seven-day forecast. Departures need `GOLEMIO_API_KEY`. The stop IDs and permitted lines live in `src/models/enums.py`. Malešická uses 146 and 155, Olgy Havlové uses 133. The backend filters cancellations, sorts by departure and keeps up to five per stop.

Set `TODOIST_API_KEY` and one or both `TODOIST_PROJECT_1` and `TODOIST_PROJECT_2`. Project names stay cached for six hours. Tasks refresh independently per project. A failed project keeps the previous list and is marked stale.

For Google Calendar, enable Calendar access for the service account and share each calendar with its email. Point `GOOGLE_SERVICE_ACCOUNT_FILE` at the private JSON key. Configure `GOOGLE_CALENDAR_REJDY_ID` and `GOOGLE_CALENDAR_ZUZ_ID` with the respective names. Czech and Slovak holiday calendars have defaults. Set an ID to an empty string to disable that calendar. Optional color overrides use the corresponding name prefix and `_COLOR` with quoted hex values. Each calendar loads every page in a six-week Monday-first window. All-day end dates are exclusive. Timed entries use UTC on the wire.

NHL needs no account. Set `NHL_SEASON` only to override the automatic eight-digit season. Standings and the projected bracket use a 30-minute period. Leaders refresh hourly and on phase changes. A projected bracket alone does not trigger playoff mode. Photo configuration and access controls are in [deployment](deployment.md).

## Code entry points

`main.py` starts the services. `src/config.py` loads defaults, `src/routes.py` serves the kiosk, `src/websocket_manager.py` handles connections and `src/system_info.py` samples host metrics. `src/models` contains feed parsers and wire data. [Architecture](architecture.md) covers threading and lifecycle.
