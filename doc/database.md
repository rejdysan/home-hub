# Sensor history

The database path is `DB_NAME`, relative to the project root unless absolute. The default is `sensors.db`. Keep this file and its SQLite sidecars private. See [the upgrade instructions](deployment.md#upgrade-an-existing-pi) before switching a deployed checkout.

## Schema and writes

`src/database.py` upgrades unversioned databases to `PRAGMA user_version=1`. It preserves the existing tables, column names and trigger. A newer version raises an error at startup. All persisted timestamps use UTC.

| Object | Purpose |
| --- | --- |
| `reading` | Historical samples with `id`, `sensor`, `property`, `temp` and `ts` |
| `current_status` | Most recent persisted value per `(sensor, property)` |
| `update_current_status` | Insert trigger that updates the current row in the same transaction |
| `idx_reading_ts` | Index for time ranges and retention |

The legacy `temp` column stores a numeric value for any property. Interpret it as Celsius, percent or hPa according to `property`. The dashboard reads its live snapshot from memory. It can show newer data than `current_status`. On restart a saved value remains offline until the device reports again.

The collector groups readings over 250 ms and writes eligible streams in one transaction. `MQTT_SAVE_THROTTLE` defaults to 60 seconds per sensor and property. The next eligible message starts a new sample. A failed batch retains the latest pending value per stream. Recovery resumes writes without an unbounded queue.

One lock serializes access to a shared SQLite connection. WAL with `synchronous=NORMAL` allows SQLite to reuse space and reduces sync work. A power loss can lose recent commits. Keep backups off the Pi.

## Retention and inspection

The service checks every ten minutes and cleans up once on or after the configured hour, including after a late boot. It retries failures. It deletes rows older than `DB_CLEANUP_DAYS` (30 by default) in batches of at most 2,000. The trigger-maintained status table survives retention. SQLite can reuse the freed pages without a scheduled full database rewrite.

```sh
sqlite3 -readonly sensors.db 'SELECT sensor, property, temp, ts FROM current_status ORDER BY sensor, property;'
sqlite3 -readonly sensors.db 'SELECT MIN(ts), MAX(ts) FROM reading;'
sqlite3 -readonly sensors.db 'PRAGMA quick_check;'
```

Diagnostics report the database and WAL size, the oldest sample and the latest retention run. An unchanged file size after deletion is normal.
