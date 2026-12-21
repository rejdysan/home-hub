# Raspberry Pi deployment

The supplied service assumes user `pi` and `/home/pi/home-hub`. Adjust the paths together if the actual installation differs. Use a single application process. Keep a working copy of the previous release until the check at the end succeeds.

## Upgrade an existing Pi

The service now keeps temperature, humidity and pressure readings in memory. The old `DB_NAME`, `DB_CLEANUP_DAYS`, `DB_CLEANUP_HOUR` and `MQTT_SAVE_THROTTLE` settings have no effect. Home Hub never opens or creates a sensor database. Existing installations can remove the legacy `sensors.db` and its sidecars after stopping the old service and switching to the new code. Earlier Git history may still contain historical data.

Keep private configuration in the ignored `.env` file in the project root and restrict it to the service account with `chmod 600 .env`. Use the names in [the settings template](../.env.example). Keep the Google service account key outside `src/static`. A browser can read files in that directory, including `js/constants.js`. Replace any credentials that have been exposed. Remove unused traffic tile keys.

For a clean checkout, use `git pull --ff-only` on the intended branch. Stop on any Git error and resolve it before restarting the service. Avoid automatic stash and reapply steps on the running installation. A conflicted JavaScript file can prevent dashboard startup even when the backend responds.

### One-time migration from a conflicted checkout

The [Pi upgrade helper](../tools/upgrade-live-sensors.sh) handles a failed stash reapplication with a deleted-by-us `sensors.db` and both sides editing `src/static/js/constants.js`. It also accepts a clean checkout or just the local JavaScript change. Other tracked changes stop the upgrade. Run from the service directory on `main` as the Pi user. The helper assumes a service named `homehub` and port 8000.

**This permanently deletes the working copy of `sensors.db` and its sidecars without a backup.** The helper saves any changed JavaScript in a private directory under the user's home, restores the release code, restarts the service and checks the served scripts. It leaves `.env`, previous Git stashes and custom database paths alone. Move supported private settings to `.env` locally. Never reapply the conflicted stash to the running dashboard.

After this release has reached `main`, use the following commands. For a test deployment, substitute `perf/live-sensors` for `main` in the branch assignment.

```bash
branch=main
git fetch origin "refs/heads/${branch}:refs/remotes/origin/$branch" &&
git show "origin/${branch}:tools/upgrade-live-sensors.sh" | bash -s -- --delete-sensors-db "$branch"
```

Reload Chromium once the script verifies the dashboard files. If the kiosk starts at boot, rebooting the Pi will also reload it.

### Routine Pi updates

After the one-time migration, install the [updater](../tools/update-homehub.sh) as the Pi user. This replaces any older script at the same path.

```bash
cd "$HOME/home-hub"
install -m 700 tools/update-homehub.sh "$HOME/update-homehub.sh"
```

For future releases, run `~/update-homehub.sh` from any directory. The script checks the service directory and local changes, fetches `origin/main`, and accepts only fast-forward updates. It never stashes, commits or pushes local files. It installs and checks dependencies on the first run and whenever `requirements.txt` changes. It validates the app configuration, restarts the backend even if only settings changed, then checks the HTTP endpoint and compares the served dashboard files with the checkout. If a check fails, address the reported error before retrying. A failed install or restart can leave the checkout at the new revision. Reload Chromium after frontend changes.

Keep all device settings in `~/home-hub/.env`. Use `MORNING_MODE_START`, `DAY_MODE_START` and `NIGHT_MODE_START` for the Prague schedule. Use seconds for `NHL_TILE_ROTATE_INTERVAL` and `PHOTOS_TILE_ROTATE_INTERVAL`. The app serves those five public values through `/api/config`, with rotation intervals converted to milliseconds. The tracked `src/static/js/constants.js` contains fallback values and shared browser functions. Leave that file unchanged on the Pi.

## Installation

Install Python 3.11 or newer, virtual environment support, Chromium, curl and Mosquitto. On a new Raspberry Pi OS installation with the repository already present, run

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

`/health` returns 503 during an MQTT outage. The dashboard still works. Confirm that diagnostics show the expected sensors, MQTT connection and source statuses. Check `journalctl -u homehub -n 50` for startup errors. To roll back, stop the new service, restore the previous checkout, service file and environment, reload systemd and start the old service.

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
