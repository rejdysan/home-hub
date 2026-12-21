"""Batch changed live readings and send sensor availability transitions."""

import asyncio

from src import mqtt_handler, sensor_cache
from src.config import config
from src.websocket_manager import manager


class Sensors:
    def __init__(self):
        self.changed = {}
        self.previous_status = {}
        self.timer = None

    def accept(self, name, prop, value):
        old = sensor_cache.get(name, prop)
        reading = sensor_cache.update(name, prop, value)
        if old is None or old.temp != value:
            self.changed[name, prop] = reading
        if self.timer is None and (self.changed or not self.previous_status.get(name)):
            self.timer = asyncio.get_running_loop().call_later(0.25, self.flush)

    def status(self):
        statuses = mqtt_handler.get_sensor_status()
        online = {k: v.online for k, v in statuses.items()}
        if online != self.previous_status:
            self.previous_status = online
            manager.publish("sensor_status", {k: v.to_dict() for k, v in statuses.items()})

    def flush(self):
        self.timer = None
        if self.changed:
            manager.publish("sensors", [reading.to_dict() for reading in self.changed.values()])
            self.changed.clear()
        self.status()

    async def monitor(self):
        while True:
            self.status()
            await asyncio.sleep(config.SENSOR_STATUS_CHECK_INTERVAL)

    def close(self):
        if self.timer is not None:
            self.timer.cancel()
            self.timer = None
        self.changed.clear()
        sensor_cache.clear()
