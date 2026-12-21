# Raspberry Pi deployment

The supplied service assumes user `pi` and `/home/pi/home-hub`. Adjust the paths together if the actual installation differs. Use a single application process. Keep a working copy of the previous release until the check at the end succeeds.

## Upgrade an existing Pi

**Back up before changing branches or replacing the working directory.** Earlier releases tracked `sensors.db`. A Git update can remove a tracked copy. The new release ignores the file. The following example uses the default database location. Check `DB_NAME` first and substitute the configured path if needed.

```sh
cd /home/pi/home-hub
umask 077
backup=$(mktemp -d "$HOME/homehub-backup.XXXXXXXX")
printf '%s\n' "$backup"
sudo systemctl stop homehub
test -s sensors.db && sqlite3 -readonly sensors.db ".backup '$backup/sensors.db'"
sqlite3 -readonly "$backup/sensors.db" 'PRAGMA quick_check;'
cp -p .env "$backup/"
git rev-parse HEAD > "$backup/revision"
```

Verify that the backup exists and reports `ok`. Keep the service-account key and original photos safe separately. If backup fails, restart the old service and resolve the error before continuing. Install the new code in a clean checkout, retaining the old checkout for rollback. Avoid overwriting an existing database or environment file. Restore the backup to the configured path if absent before starting the new service. Use `sqlite3 -readonly sensors.db 'PRAGMA quick_check;'` again.

Compare existing settings against [the template](../.env.example). Existing values win over defaults. Check `MQTT_SAVE_THROTTLE`, the kiosk and photo intervals, coordinates, Todoist project IDs, HTTP bind address and remote access. Remove obsolete traffic tile keys from the local configuration. Disable any unused external key in its provider console. Previously committed secrets or data remain in Git history.

## Installation

Install Python 3.11 or newer, virtual environment support, Chromium, curl, SQLite and Mosquitto. On a new Raspberry Pi OS installation with the repository already present, run

```sh
cd /home/pi/home-hub
python3 -m venv venv
venv/bin/python -m pip install -r requirements.txt
venv/bin/python -m pip check
cp -n .env.example .env
chmod 600 .env
```

Edit `.env` before starting the service. When using Google services, give the service user read access to the private key and restrict its permissions. Set up an authenticated MQTT listener for the Pico boards on the home network. Give the service read access to `pico/+/+`. Use separate publisher credentials. See [sensor setup](iot-devices/setup.md).

```sh
sudo install -m 0644 homehub.service /etc/systemd/system/homehub.service
sudo systemctl daemon-reload
sudo systemctl enable --now mosquitto
sudo systemctl enable homehub
sudo systemctl restart homehub
systemctl status homehub --no-pager
curl -fsS http://127.0.0.1:8000/api/config
curl -sS http://127.0.0.1:8000/health
```

`/health` returns 503 during an MQTT outage. The dashboard still works. Confirm that diagnostics show the expected sensors, database and source statuses. Check `journalctl -u homehub -n 50` for startup errors. To roll back, stop the new service, restore the previous checkout, service file, environment and verified backup at the configured paths, reload systemd and start the old service.

## Chromium startup

Launch [start-kiosk.sh](../start-kiosk.sh) from the desktop session. It waits for the configuration endpoint and opens `/?kiosk=1` in a dedicated browser profile. If using a custom launcher, append `?kiosk=1` to its dashboard URL. A browser already in fullscreen at page load also uses the hands-free view by default. Use `/?kiosk=0` to force the interactive view. With a desktop that supports XDG autostart, save this as `~/.config/autostart/homehub.desktop`.

```ini
[Desktop Entry]
Type=Application
Name=Home Hub
Exec=/home/pi/home-hub/start-kiosk.sh
```

For other desktops, add the same command to the compositor’s startup file. Replace duplicate kiosk launchers. If using a custom port, set `PORT` as a plain number in `.env` or export the same value to the launcher. Keep loopback reachable.

## Access

The default listener is `127.0.0.1:8000`. Local clients use the loopback host and origin. For remote maintenance, a tunnel to the Pi can keep the service on loopback.

```sh
ssh -N -L 8000:127.0.0.1:8000 pi@raspberrypi5.local
```

Open `http://127.0.0.1:8000/?kiosk=0` or `http://127.0.0.1:8000/diagnostics` on the client. If a separate remote origin is needed, configure `DASHBOARD_USER`, a strong `DASHBOARD_PASSWORD` and `ALLOWED_ORIGINS` as a comma-separated list of exact origins including scheme and any non-default port. Use a TLS proxy on the Pi, preserve the public Host, Origin and Authorization headers, and forward WebSocket upgrades. Avoid rewriting the public Host to localhost. Basic credentials require a protected connection. A remote host without an allowed origin and password cannot use the dashboard.

## Photos

Place files in `/home/pi/home-hub/photos` or configure `PHOTOS_DIR`. Local subfolder names become captions. To use Google Drive, enable the Drive API for the Calendar service account, share the chosen folder with its email as Viewer and put the folder ID in `PHOTOS_DRIVE_FOLDER_ID`. An empty source setting disables that source. Drive and local sources can run together.

Use a separate `PHOTOS_CACHE_DIR` for disposable previews. The service imports one image at a time, keeping a 1,200-pixel JPEG and a tiny blurred background by default. It reuses cached images after restart. A changed size setting rebuilds previews. Scans start at 15-minute intervals and can slow to hourly when unchanged. Imports pause below 256 MiB of free space. A failed listing keeps previously indexed images for that source. The next successful listing removes deleted items.

## Measuring CPU

Take equivalent samples on the same display before and after deployment. Copy [the standalone sampler](../tools/sample_cpu.py) to the old installation if needed. Run it from the Python environment that contains psutil.

```sh
venv/bin/python tools/sample_cpu.py --seconds 120
```

Close diagnostics during the sample. Record mode, resolution, refresh rate, active displays and whether photo import is running. Use the same dayside content where possible, then repeat at night. The sampler reports total CPU across all logical cores and groups long-lived processes, including Chromium renderer, GPU, Python and display server. Short-lived processes can account for a difference between the groups and total CPU. On four cores, a fully busy single core contributes about 25% of total capacity. Compare actual readings before drawing conclusions.
