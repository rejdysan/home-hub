"""One Prague schedule shared by API workers, the sampler and kiosk clients."""

import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from src.config import config

PRAGUE = ZoneInfo("Europe/Prague")


def starts():
    return (config.MORNING_MODE_START, config.DAY_MODE_START, config.NIGHT_MODE_START)


def mode(now=None):
    morning, day, night = starts()
    clock = (now or datetime.now(PRAGUE)).strftime("%H:%M")
    if clock < morning or clock >= night:
        return "night"
    return "morning" if clock < day else "day"


def next_boundary(now):
    times = starts()
    for hour in times:
        candidate = now.replace(hour=int(hour[:2]), minute=int(hour[3:]), second=0, microsecond=0)
        if candidate > now:
            return candidate
    return (now + timedelta(days=1)).replace(
        hour=int(times[0][:2]), minute=int(times[0][3:]), second=0, microsecond=0
    )


def interval(source, current, base):
    """None suspends a source until the next boundary."""
    if source == "transport":
        return {"night": None, "morning": base, "day": max(45, base)}[current]
    if source == "todoist":
        return {"night": None, "morning": base, "day": max(1800, base)}[current]
    if source == "nhl" and current != "day":
        return max(1800, base)
    if current == "night":
        return max({"weather": 1800, "calendar": 1800, "system": 60}.get(source, 0), base)
    return base


async def wait(source, seconds=None, *, prefetch=0):
    """Use elapsed real seconds across DST boundaries. Recheck after clock jumps."""
    now = datetime.now(PRAGUE)
    boundary = next_boundary(now)
    until = boundary.timestamp() - now.timestamp()
    if prefetch and until > prefetch:
        until -= prefetch
    if source == "nameday":
        midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=2, microsecond=0)
        until = midnight.timestamp() - now.timestamp()
    delay = max(1, min(until, seconds) if seconds is not None else until)
    target = now.timestamp() + delay
    while delay > 0:
        await asyncio.sleep(min(delay, 300))
        stamp = datetime.now(PRAGUE).timestamp()
        if stamp < now.timestamp():
            return
        delay = target - stamp
