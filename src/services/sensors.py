"""Coalesce live deltas separately from persistent history samples."""

import asyncio
import time
from datetime import datetime

from src import database, mqtt_handler, sensor_cache
from src.config import config
from src.core.schedule import PRAGUE
from src.core.state import state
from src.logger import logger
from src.websocket_manager import manager


class Sensors:
    def __init__(self):
        self.changed = {}
        self.pending = {}
        self.saved = {}
        self.previous_status = {}
        self.timer = None
        self.writer = None

    def accept(self, name, prop, value):
        key = (name, prop)
        old = sensor_cache.get(name, prop)
        reading = sensor_cache.update(name, prop, value)
        if not old or old.temp != value:
            self.changed[key] = reading.to_dict()
        if time.monotonic() - self.saved.get(key, -float("inf")) >= config.MQTT_SAVE_THROTTLE:
            self.pending[key] = reading
        if not self.timer and (self.changed or self.pending or not self.previous_status.get(name)):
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
            manager.publish("sensors", list(self.changed.values()))
            self.changed.clear()
        self.status()
        if self.pending and (not self.writer or self.writer.done()):
            self.writer = asyncio.create_task(self.persist())

    async def persist(self):
        while self.pending:
            batch, self.pending = self.pending, {}
            try:
                await asyncio.to_thread(database.save_readings, list(batch.values()))
            except Exception:
                self.pending = {**batch, **self.pending}
                state.storage_ok = False
                state.report("storage", "error")
                logger.exception("History write failed")
                return
            if not state.storage_ok:
                state.report("storage", "ready")
            state.storage_ok = True
            for key in batch:
                self.saved[key] = time.monotonic()
                self.pending.pop(key, None)

    async def monitor(self):
        while True:
            self.status()
            if self.pending and not self.timer:
                self.flush()
            await asyncio.sleep(config.SENSOR_STATUS_CHECK_INTERVAL)

    async def finish(self):
        if self.timer:
            self.timer.cancel()
        self.flush()
        if self.writer:
            await self.writer


async def cleanup():
    last = None
    while True:
        now = datetime.now(PRAGUE)
        if now.hour >= config.DB_CLEANUP_HOUR and last != now.date():
            try:
                count = await asyncio.to_thread(database.cleanup_old_readings, config.DB_CLEANUP_DAYS)
                last = now.date()
                state.last_cleanup = {"time": int(time.time()), "deleted": count}
                state.report("retention", "ready")
            except Exception:
                state.report("retention", "error")
                logger.exception("History cleanup failed")
        await asyncio.sleep(600)
