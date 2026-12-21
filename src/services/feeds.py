"""Fetch only the data that the current display mode needs."""

import asyncio
import time

from src.config import config
from src.core.schedule import interval, mode, wait
from src.core.state import state
from src.logger import logger
from src.models import (
    BUS_STOP_LINES,
    WEATHER_CURRENT_PARAMS,
    WEATHER_DAILY_PARAMS,
    WEATHER_HOURLY_PARAMS,
    ApiUrl,
    BusDepartures,
    BusStop,
    GolemioResponse,
    NamedayResponse,
    OpenMeteoResponse,
    TodoistProject,
    TodoistTaskResponse,
)
from src.services.library import PROJECT_ROOT, get_calendar_service


async def poll(source, seconds, fetch, enabled=True):
    if not enabled:
        state.report(source, "disabled")
        return
    while True:
        period = interval(source, mode(), seconds)
        if period is None:
            state.report(source, "paused")
            await wait(source)
            continue
        started = time.monotonic()
        try:
            value, partial = await fetch()
            previous = state.data.get(source)
            if (
                isinstance(previous, dict)
                and "updated" in previous
                and {**value, "updated": previous["updated"]} == previous
            ):
                # The success timestamp travels in feed metadata instead.
                pass
            else:
                state.update(source, value)
            status = "partial" if partial else "ready"
        except Exception as exc:
            logger.warning("%s fetch failed (%s), retaining cached data", source, type(exc).__name__)
            status = "error"
            if source == "nameday":
                period = min(period, 300)
        state.report(source, status, round((time.monotonic() - started) * 1000), period)
        await wait(source, period)


async def request(client, url, **kwargs):
    response = await client.get(url, **kwargs)
    response.raise_for_status()
    return response.json()


async def weather(client):
    data = await request(
        client,
        ApiUrl.OPEN_METEO.value,
        params={
            "latitude": config.LOCATION_LATITUDE,
            "longitude": config.LOCATION_LONGITUDE,
            "current": ",".join(WEATHER_CURRENT_PARAMS),
            "daily": ",".join(WEATHER_DAILY_PARAMS),
            "hourly": ",".join(WEATHER_HOURLY_PARAMS),
            "past_hours": 2,
            "forecast_hours": 22,
            "timezone": "Europe/Prague",
            "forecast_days": 7,
        },
    )
    return OpenMeteoResponse.from_dict(data).to_current_weather().to_dict(), False


async def nameday(client):
    data = await request(client, ApiUrl.NAMEDAY.value, params={"country": "sk"})
    if not data.get("data", {}).get("sk"):
        raise ValueError("No nameday")
    return NamedayResponse.from_dict(data).nameday, False


LINES = {stop.value: {line.value for line in lines} for stop, lines in BUS_STOP_LINES.items()}


def departures(data):
    if not isinstance(data.get("departures"), list):
        raise ValueError("Missing departure list")
    groups = {key: [] for key in LINES}
    for dep in GolemioResponse.from_dict(data).departures:
        stop = dep.stop.id
        if dep.trip.is_canceled or dep.route.short_name not in LINES.get(stop, ()):
            continue
        bus = dep.to_bus_departure()
        if bus.departure is None and bus.mins is not None:
            bus.departure = int(time.time()) + 60 * bus.mins
        groups[stop].append(bus)

    def first(stop):
        return sorted(groups[stop.value], key=lambda bus: bus.departure or float("inf"))[:5]

    return BusDepartures(first(BusStop.MALESICKA), first(BusStop.OLGY_HAVLOVE)).to_dict()


async def bus(client):
    data = await request(
        client,
        ApiUrl.GOLEMIO_DEPARTURES.value,
        params=[("ids", stop.value) for stop in BusStop] + [("mode", "departures"), ("limit", 100)],
        headers={"X-Access-Token": config.GOLEMIO_API_KEY},
    )
    return departures(data), False


class Todoist:
    def __init__(self, client):
        self.client = client
        self.ids = [key for key in (config.TODOIST_PROJECT_1, config.TODOIST_PROJECT_2) if key]
        self.names = {}
        self.projects = {}

    async def project(self, key):
        headers = {"Authorization": f"Bearer {config.TODOIST_API_KEY}"}
        if key not in self.names or time.monotonic() - self.names[key][0] >= 21600:
            info = await request(self.client, ApiUrl.TODOIST_PROJECTS.value + "/" + key, headers=headers)
            self.names[key] = time.monotonic(), info["name"]
        tasks = []
        params = {"project_id": key}
        while True:
            result = await request(
                self.client, ApiUrl.TODOIST_TASKS.value, headers=headers, params=params
            )
            for raw in result["results"]:
                task = TodoistTaskResponse.from_dict(raw)
                if not task.is_completed:
                    tasks.append(task.to_todoist_task())
            if not result.get("next_cursor"):
                break
            if params.get("cursor") == result["next_cursor"]:
                raise ValueError("Repeated cursor")
            params["cursor"] = result["next_cursor"]
        tasks.sort(key=lambda t: t.order)
        return TodoistProject(key, self.names[key][1], tasks).to_dict()

    async def fetch(self):
        results = await asyncio.gather(*(self.project(key) for key in self.ids), return_exceptions=True)
        failed = []
        for key, result in zip(self.ids, results):
            if isinstance(result, Exception):
                failed.append(key)
            else:
                self.projects[key] = result
        if len(failed) == len(self.ids):
            raise RuntimeError("Todoist unavailable")
        return {
            "projects": [
                self.projects.get(key, {"id": key, "name": "Unavailable", "tasks": []})
                for key in self.ids
            ],
            "failed": failed,
        }, bool(failed)


def jobs(client):
    service = get_calendar_service()
    todo = Todoist(client)

    async def calendar():
        data = await asyncio.to_thread(service.fetch_events)
        return data.to_dict(), service.partial

    return [
        poll(
            "calendar",
            config.GOOGLE_CALENDAR_UPDATE_INTERVAL,
            calendar,
            service and (PROJECT_ROOT / config.GOOGLE_SERVICE_ACCOUNT_FILE).is_file(),
        ),
        poll("transport", config.BUS_UPDATE_INTERVAL, lambda: bus(client), config.GOLEMIO_API_KEY),
        poll("todoist", config.TODOIST_UPDATE_INTERVAL, todo.fetch, config.TODOIST_API_KEY and todo.ids),
        poll("weather", config.WEATHER_UPDATE_INTERVAL, lambda: weather(client)),
        poll("nameday", config.NAMEDAY_UPDATE_INTERVAL, lambda: nameday(client)),
    ]
