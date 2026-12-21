"""Latest reading for each sensor and property, owned by the asyncio event loop."""

from datetime import UTC, datetime

from src.models import SensorReading

_cache: dict[tuple[str, str], SensorReading] = {}


def get(name: str, prop: str) -> SensorReading | None:
    return _cache.get((name, prop))


def update(name: str, prop: str, val: float) -> SensorReading:
    reading = SensorReading(sensor=name, prop=prop, temp=val, ts=datetime.now(UTC).isoformat())
    _cache[name, prop] = reading
    return reading


def get_all_as_dicts() -> list[dict]:
    return [reading.to_dict() for reading in _cache.values()]


def clear() -> None:
    _cache.clear()
