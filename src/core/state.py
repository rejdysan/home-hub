"""Only the asyncio event loop mutates snapshots, counters and feed status."""

from collections import deque
from time import time

from src import mqtt_handler, sensor_cache
from src.websocket_manager import manager


class State:
    def __init__(self):
        self.data = {}
        self.feeds = {}
        self.errors = deque(maxlen=20)
        self.history = deque(maxlen=240)
        self.started = time()
        self.storage_ok = True
        self.last_cleanup = None
        self.library = None

    def snapshot(self):
        return {
            "type": "initial",
            **self.data,
            "feeds": self.feeds,
            "sensors": sensor_cache.get_all_as_dicts(),
            "sensor_status": {k: v.to_dict() for k, v in mqtt_handler.get_sensor_status().items()},
        }

    def update(self, topic, value):
        if self.data.get(topic) != value:
            self.data[topic] = value
            manager.publish(topic, value)

    def report(self, source, status, duration=None, interval=None):
        now = int(time())
        prev = self.feeds.get(source, {})
        success = now if status == "ready" else prev.get("success")
        if status in ("error", "partial"):
            self.errors.append({"time": now, "source": source, "status": status})
        self.feeds[source] = {"status": status, "success": success, "ms": duration, "interval": interval}
        if status != prev.get("status") or success != prev.get("success"):
            manager.publish("feeds", self.feeds)


state = State()
