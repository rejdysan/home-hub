# Architecture

```text
Pico boards -> Mosquitto -> Paho network thread -> asyncio sensor cache
                                                     |        |
                                                     |        +--> SQLite worker
HTTP feeds -> async pollers --------------------> shared state
Google services -> worker threads -------------------|
                                                     +--> per-display queues -> WebSocket
Photo folders -> paced import -> JPEG cache -------------------------------> HTTP
Host counters -> rounded readings -> shared state
              -> bounded sample history ------------------------------> diagnostics
```

## Process lifetime

`main.py` creates one FastAPI lifespan, one broker connection and one shared HTTP client. Run a single Uvicorn worker. Each additional worker would start separate collectors and produce duplicate writes. The service loads the most recent saved readings before it subscribes. It reconnects to an unavailable broker in the background.

Paho validates payloads on its network thread. The callback schedules work on the event loop with `call_soon_threadsafe`. The event loop owns live readings, feed snapshots and client queues. A lock protects broker timestamps. Blocking calls to Calendar, the photo importer and database workers run outside the request loop.

On shutdown the service detaches the callback, stops Paho, cancels and joins its jobs, flushes pending history and closes SQLite. Systemd can restart it on failure.

## Keeping the display current

`src/core/schedule.py` calculates the next Prague boundary using elapsed seconds across clock changes. `src/services/feeds.py` shares request and failure handling. A partial response from one project or calendar preserves its cached data while the other sources advance. `src/services/nhl.py` owns season changes and scoreboard logic. `src/services/library.py` constructs Calendar and photo services.

`src/core/state.py` holds the latest snapshot. It compares new payloads with the previous values and reports refresh times separately. Each connected client gets an initial snapshot and one bounded queue of pending topics. New readings merge by sensor and property. Slow sends time out independently. Reconnecting clients start from a fresh snapshot.

The viewer caches messages during night mode and stops hidden rendering. It does no client-side polling for sensor values or feed data. Diagnostics request detailed process counters separately. [API](api-reference.md) describes the wire format.
