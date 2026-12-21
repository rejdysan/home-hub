"""Low-frequency metrics. Detailed process inspection runs only on diagnostics requests."""

import asyncio
import math
import socket
import sqlite3
import time

import psutil

from src import database, mqtt_handler
from src.config import config
from src.core.schedule import interval, mode, wait
from src.core.state import state
from src.logger import logger
from src.models import THERMAL_SENSOR_PRIORITY


def temperature():
    try:
        sensors = psutil.sensors_temperatures()
        for key in THERMAL_SENSOR_PRIORITY:
            # Raspberry Pi kernels can expose cpu_thermal or cpu-thermal.
            entries = sensors.get(key.value) or sensors.get(key.value.replace("_", "-"))
            if entries:
                value = entries[0].current
                if value is not None and math.isfinite(value):
                    return round(value, 1)
    except (AttributeError, OSError):
        pass
    return None


def network():
    stats = psutil.net_if_stats()
    return [
        name
        for name, addrs in psutil.net_if_addrs().items()
        if name in stats
        and stats[name].isup
        and any(a.family == socket.AF_INET and not a.address.startswith("127.") for a in addrs)
    ]


def health():
    return {
        "mqtt": mqtt_handler.mqtt_connected,
        "database": state.storage_ok and database.database_ready(),
        "network": bool(network()),
    }


async def monitor_system():
    process = psutil.Process()
    previous = psutil.net_io_counters()
    last = time.monotonic()
    disk_at = 0
    disk = None
    process.cpu_percent()
    psutil.cpu_percent()
    while True:
        period = interval("system", mode(), config.SYSTEM_MONITOR_INTERVAL)
        try:
            now = time.monotonic()
            ram = psutil.virtual_memory()
            io = psutil.net_io_counters()
            if disk is None or now - disk_at >= 300:
                disk = psutil.disk_usage("/")
                disk_at = now
            elapsed = max(now - last, 0.001)
            stats = {
                "cpu": psutil.cpu_percent(),
                "cpu_temp": temperature(),
                "python": round(process.cpu_percent() / (psutil.cpu_count() or 1), 2),
                "ram_pct": ram.percent,
                "ram_used": round((ram.total - ram.available) / 2**30, 1),
                "ram_total": round(ram.total / 2**30, 1),
                "disk_pct": disk.percent,
                "disk_used": round(disk.used / 2**30, 1),
                "disk_total": round(disk.total / 2**30, 1),
                "net_recv": round((io.bytes_recv - previous.bytes_recv) / elapsed / 1024, 1),
                "net_sent": round((io.bytes_sent - previous.bytes_sent) / elapsed / 1024, 1),
            }
            previous = io
            last = now
            # Only send changes visible at the precision of the header. The
            # first CPU reading has no meaningful sampling window yet.
            state.update(
                "metrics",
                {
                    "cpu": round(stats["cpu"]) if state.history else None,
                    "cpu_temp": round(stats["cpu_temp"]) if stats["cpu_temp"] is not None else None,
                    "ram_pct": round(stats["ram_pct"]),
                    "disk_pct": round(stats["disk_pct"]),
                },
            )
            state.history.append({"time": int(time.time()), **stats})
        except (OSError, psutil.Error, TypeError, ValueError, OverflowError):
            state.update("metrics", {})
            logger.exception("System monitor failed")
        try:
            state.update("health", await asyncio.to_thread(health))
        except (OSError, psutil.Error):
            logger.exception("Health check failed")
        await wait("system", period)


def process_totals():
    # Aggregate Chromium subprocesses. Never include command lines or credentials.
    totals = {}
    for proc in psutil.process_iter(["name", "cpu_percent", "memory_info"]):
        try:
            name = proc.info["name"] or "other"
            if "chrom" in name.lower():
                name = "Chromium"
            group = totals.setdefault(name, {"name": name, "cpu": 0, "rss": 0, "count": 0})
            group["count"] += 1
            group["cpu"] += round((proc.info["cpu_percent"] or 0) / (psutil.cpu_count() or 1), 2)
            group["rss"] += getattr(proc.info["memory_info"], "rss", 0)
        except psutil.Error:
            continue
    return sorted(totals.values(), key=lambda g: (g["cpu"], g["rss"]), reverse=True)[:8]


def diagnostics():
    try:
        processes = process_totals()
    except (OSError, psutil.Error):
        processes = []
    try:
        db = database.get_database_stats()
    except (OSError, sqlite3.Error):
        db = {}
    return {"processes": processes, "interfaces": network(), "db": db}
