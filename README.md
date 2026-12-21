# Home Hub

Home Hub is a Raspberry Pi dashboard for a household in Prague. A single FastAPI service keeps the latest Pico readings in memory and feeds a Chromium kiosk over WebSocket. After a restart, each room shows a dash until its next MQTT reading. The browser uses native JavaScript modules and local CSS.

| Prague time by default | Display |
| --- | --- |
| 05:30 to 08:00 | Calendar, Todoist lists, departures and weather |
| 08:00 to 22:00 | Calendar, photos, NHL, departures and weather |
| 22:00 to 05:30 | Dim clock and date |

The top bar combines time, date, Slovak name day, room temperatures and balcony readings with total CPU usage, Pi temperature, RAM usage and disk usage. The [hands-free display](http://127.0.0.1:8000/?kiosk=1) keeps the compact month on screen. Busy dates and long task lists advance automatically. No input is required.

The [interactive dashboard](http://127.0.0.1:8000/?kiosk=0) retains **Week**, **Month**, **Wide**, expanded calendar, date details and diagnostics. Changing the browser layout leaves the wall display alone.

## Getting started

Use Python 3.11 or newer. From a new checkout run

```sh
python3 -m venv venv
. venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
python main.py
```

Open [the dashboard](http://127.0.0.1:8000/) or [diagnostics](http://127.0.0.1:8000/diagnostics) on the same machine. The app can start without the MQTT broker. Private integrations need their own credentials in `.env`. See the [settings template](.env.example).

[Upgrading an existing Pi](doc/deployment.md#upgrade-an-existing-pi) covers local credentials and older sensor files. Keep passwords in the Pi’s ignored `.env` file. Dashboard JavaScript is visible to the browser. Install the [routine updater](doc/deployment.md#routine-pi-updates) to update with `~/update-homehub.sh`.

## Tests

```sh
python -m unittest discover -s tests -v
node --test tests/calendar.mjs
bash tests/update-homehub.sh
```

The browser checks use the Playwright package and Chromium. Install these in a temporary directory on a development computer. The tests supply simulated HTTP and WebSocket responses and use no real calendar, photo library or MQTT service.

```sh
tools=$(mktemp -d)
npm install --prefix "$tools" playwright
"$tools/node_modules/.bin/playwright" install chromium
NODE_PATH="$tools/node_modules" node tests/kiosk.cjs
```

Set `HUB_PREVIEWS` to an existing output directory to write screenshots. The optional team logos come from files named `BOS_dark.svg` etc. in that directory. The NHL shield is bundled.

## Documentation

- [Operation](doc/OVERVIEW.md) and [Pi deployment](doc/deployment.md)
- [Architecture](doc/architecture.md) and [backend settings](doc/backend.md)
- [HTTP and WebSocket API](doc/api-reference.md) and [frontend](doc/frontend.md)
- [Pico setup and wiring](doc/iot-devices/setup.md)

## License

MIT. The [NHL shield](https://assets.nhle.com/logos/nhl/svg/NHL_dark.svg) and team marks belong to their respective owners.
