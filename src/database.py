"""SQLite storage, UTC timestamps, a single serialized writer and bounded retention."""

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from src.config import config
from src.models import SensorReading

DB_PATH = Path(__file__).resolve().parents[1] / config.DB_NAME
_lock = threading.Lock()
_connection = None


@contextmanager
def get_db_connection():
    global _connection
    with _lock:
        if _connection is None:
            db = sqlite3.connect(DB_PATH, timeout=3, check_same_thread=False)
            try:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("PRAGMA synchronous=NORMAL")
            except Exception:
                db.close()
                raise
            _connection = db
        with _connection:
            yield _connection


def close_all_connections():
    global _connection
    with _lock:
        if _connection is not None:
            _connection.close()
            _connection = None


def init_db():
    # Keep the existing 'temp' column for backwards-compatible upgrades.
    with get_db_connection() as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > 1:
            raise RuntimeError("Database is newer than this version of Home Hub")
        if version == 0:
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS reading (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, sensor TEXT NOT NULL,
                    property TEXT NOT NULL, temp REAL NOT NULL, ts DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS current_status (
                    sensor TEXT NOT NULL, property TEXT NOT NULL, temp REAL NOT NULL,
                    ts DATETIME NOT NULL, PRIMARY KEY(sensor,property)
                );
                CREATE TRIGGER IF NOT EXISTS update_current_status AFTER INSERT ON reading
                BEGIN
                    INSERT INTO current_status(sensor,property,temp,ts)
                    VALUES(NEW.sensor,NEW.property,NEW.temp,NEW.ts)
                    ON CONFLICT(sensor,property) DO UPDATE SET temp=excluded.temp,ts=excluded.ts;
                END;
                CREATE INDEX IF NOT EXISTS idx_reading_ts ON reading(ts);
                PRAGMA user_version=1;
                COMMIT;
            """)


def save_readings(readings):
    with get_db_connection() as db:
        db.executemany(
            "INSERT INTO reading(sensor,property,temp,ts) VALUES(?,?,?,?)",
            [
                (
                    r.sensor,
                    r.prop,
                    r.temp,
                    datetime.fromisoformat(r.ts).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                )
                for r in readings
            ],
        )


def get_current_status():
    with get_db_connection() as db:
        rows = db.execute(
            "SELECT sensor,property,temp,ts FROM current_status WHERE temp IS NOT NULL AND ts IS NOT NULL"
        )
        return [
            SensorReading(
                name, prop, value, datetime.fromisoformat(ts).replace(tzinfo=timezone.utc).isoformat()
            )
            for name, prop, value, ts in rows
            if name and prop
        ]


def database_ready():
    try:
        if not DB_PATH.is_file():
            return False
        with get_db_connection() as db:
            db.execute("SELECT 1 FROM current_status LIMIT 1").fetchone()
        return True
    except (sqlite3.Error, OSError):
        return False


def get_database_stats():
    with get_db_connection() as db:
        oldest = db.execute("SELECT MIN(ts) FROM reading").fetchone()[0]
        newest = db.execute("SELECT MAX(ts) FROM reading").fetchone()[0]
        size = sum(p.stat().st_size for p in (DB_PATH, Path(str(DB_PATH) + "-wal")) if p.exists())
        return {"oldest": oldest, "newest": newest, "bytes": size}


def cleanup_old_readings(days_to_keep=30):
    if days_to_keep < 1:
        raise ValueError("Invalid retention")
    total = 0
    while True:
        # Commit each batch before releasing the lock. SQLite reuses free pages.
        with get_db_connection() as db:
            count = db.execute(
                """
                DELETE FROM reading WHERE id IN (
                    SELECT id FROM reading WHERE ts < datetime('now', ?) ORDER BY ts LIMIT 2000
                )
            """,
                (f"-{days_to_keep} days",),
            ).rowcount
        total += count
        if count < 2000:
            return total
