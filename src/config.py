"""Configuration management for Home Hub application."""

import os
import re
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# Load environment variables from .env file in project root
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=env_path)


class Config:
    """Application configuration."""

    # MQTT Configuration
    MQTT_BROKER: str = os.getenv("MQTT_BROKER", "localhost")
    MQTT_PORT: int = int(os.getenv("MQTT_PORT", "1883"))
    MQTT_USER: Optional[str] = os.getenv("MQTT_USER")
    MQTT_PASS: Optional[str] = os.getenv("MQTT_PASS")
    MQTT_KEEPALIVE: int = int(os.getenv("MQTT_KEEPALIVE", "60"))

    # Server Configuration
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8000"))

    DASHBOARD_USER = os.getenv("DASHBOARD_USER", "homehub")
    DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "")
    ALLOWED_ORIGINS = {
        s.strip().rstrip("/") for s in os.getenv("ALLOWED_ORIGINS", "").split(",") if s.strip()
    }

    # API Keys
    GOLEMIO_API_KEY: Optional[str] = os.getenv("GOLEMIO_API_KEY")
    TODOIST_API_KEY: Optional[str] = os.getenv("TODOIST_API_KEY")

    # Todoist Project IDs
    TODOIST_PROJECT_1: str = os.getenv("TODOIST_PROJECT_1", "")
    TODOIST_PROJECT_2: str = os.getenv("TODOIST_PROJECT_2", "")

    # Google Calendar Configuration
    GOOGLE_SERVICE_ACCOUNT_FILE: str = os.getenv(
        "GOOGLE_SERVICE_ACCOUNT_FILE", "google_service_account.json"
    )
    GOOGLE_CALENDAR_REJDY_ID: Optional[str] = os.getenv("GOOGLE_CALENDAR_REJDY_ID")
    GOOGLE_CALENDAR_REJDY_NAME: str = os.getenv("GOOGLE_CALENDAR_REJDY_NAME", "Rejdy")
    GOOGLE_CALENDAR_ZUZ_ID: Optional[str] = os.getenv("GOOGLE_CALENDAR_ZUZ_ID")
    GOOGLE_CALENDAR_ZUZ_NAME: str = os.getenv("GOOGLE_CALENDAR_ZUZ_NAME", "Zuz")
    GOOGLE_CALENDAR_BANK_HOLIDAYS_CZ: str = os.getenv(
        "GOOGLE_CALENDAR_BANK_HOLIDAYS_CZ", "sk.czech#holiday@group.v.calendar.google.com"
    )
    GOOGLE_CALENDAR_BANK_HOLIDAYS_CZ_NAME: str = os.getenv(
        "GOOGLE_CALENDAR_BANK_HOLIDAYS_CZ_NAME", "Czech Holidays"
    )
    GOOGLE_CALENDAR_BANK_HOLIDAYS_SK: str = os.getenv(
        "GOOGLE_CALENDAR_BANK_HOLIDAYS_SK", "sk.slovak#holiday@group.v.calendar.google.com"
    )
    GOOGLE_CALENDAR_BANK_HOLIDAYS_SK_NAME: str = os.getenv(
        "GOOGLE_CALENDAR_BANK_HOLIDAYS_SK_NAME", "Slovak Holidays"
    )

    # Google Calendar Colors (hex, matching Google Calendar UI colors)
    GOOGLE_CALENDAR_REJDY_COLOR: str = os.getenv("GOOGLE_CALENDAR_REJDY_COLOR", "#7986CB")  # Lavender
    GOOGLE_CALENDAR_ZUZ_COLOR: str = os.getenv("GOOGLE_CALENDAR_ZUZ_COLOR", "#8E24AA")  # Grape
    GOOGLE_CALENDAR_BANK_HOLIDAYS_CZ_COLOR: str = os.getenv(
        "GOOGLE_CALENDAR_BANK_HOLIDAYS_CZ_COLOR", "#0B8043"
    )  # Basil
    GOOGLE_CALENDAR_BANK_HOLIDAYS_SK_COLOR: str = os.getenv(
        "GOOGLE_CALENDAR_BANK_HOLIDAYS_SK_COLOR", "#039BE5"
    )  # Peacock

    # Location
    LOCATION_LATITUDE: str = os.getenv("LOCATION_LATITUDE", "50.0755")
    LOCATION_LONGITUDE: str = os.getenv("LOCATION_LONGITUDE", "14.4378")

    # Update Intervals (in seconds)
    WEATHER_UPDATE_INTERVAL: int = int(os.getenv("WEATHER_UPDATE_INTERVAL", "600"))  # 10 minutes
    NAMEDAY_UPDATE_INTERVAL: int = int(os.getenv("NAMEDAY_UPDATE_INTERVAL", "21600"))  # 6 hours
    BUS_UPDATE_INTERVAL: int = int(os.getenv("BUS_UPDATE_INTERVAL", "20"))
    SYSTEM_MONITOR_INTERVAL: int = int(os.getenv("SYSTEM_MONITOR_INTERVAL", "15"))
    TODOIST_UPDATE_INTERVAL: int = int(os.getenv("TODOIST_UPDATE_INTERVAL", "60"))  # 60 seconds
    GOOGLE_CALENDAR_UPDATE_INTERVAL: int = int(
        os.getenv("GOOGLE_CALENDAR_UPDATE_INTERVAL", "300")
    )  # 5 minutes
    # NHL tile (rotating scores / standings / bracket / leaders)
    NHL_UPDATE_INTERVAL: int = int(os.getenv("NHL_UPDATE_INTERVAL", "300"))  # 5 minutes
    NHL_LIVE_UPDATE_INTERVAL: int = int(
        os.getenv("NHL_LIVE_UPDATE_INTERVAL", "60")
    )  # while games are live
    NHL_STANDINGS_UPDATE_INTERVAL: int = int(
        os.getenv("NHL_STANDINGS_UPDATE_INTERVAL", "1800")
    )  # 30 minutes
    NHL_LEADERS_UPDATE_INTERVAL: int = int(os.getenv("NHL_LEADERS_UPDATE_INTERVAL", "3600"))  # 1 hour
    NHL_TILE_ROTATE_INTERVAL: int = int(os.getenv("NHL_TILE_ROTATE_INTERVAL", "25"))
    # Optional override; empty means auto-derive the season from the current date (e.g. "20262027")
    NHL_SEASON: str = os.getenv("NHL_SEASON", "")

    # Photo tile (random photos, day mode). Relative paths are resolved against the project root.
    # Folder on the Pi with the originals (subfolder names become captions); empty disables it
    PHOTOS_DIR: str = os.getenv("PHOTOS_DIR", "photos")
    # Optional Google Drive folder ID, shared with the service account (GOOGLE_SERVICE_ACCOUNT_FILE)
    PHOTOS_DRIVE_FOLDER_ID: str = os.getenv("PHOTOS_DRIVE_FOLDER_ID", "")
    # Display-sized copies the tile actually loads (originals are never sent to the browser)
    PHOTOS_CACHE_DIR: str = os.getenv("PHOTOS_CACHE_DIR", "photo_cache")
    PHOTOS_MAX_EDGE: int = int(os.getenv("PHOTOS_MAX_EDGE", "1200"))
    PHOTOS_SCAN_INTERVAL: int = int(os.getenv("PHOTOS_SCAN_INTERVAL", "900"))  # 15 minutes
    PHOTOS_TILE_ROTATE_INTERVAL: int = int(os.getenv("PHOTOS_TILE_ROTATE_INTERVAL", "50"))

    # MQTT Throttle
    MQTT_SAVE_THROTTLE: int = int(os.getenv("MQTT_SAVE_THROTTLE", "60"))

    # Sensor Status Tracking
    SENSOR_OFFLINE_TIMEOUT: int = int(
        os.getenv("SENSOR_OFFLINE_TIMEOUT", "30")
    )  # 30 seconds (sensors send every 10s)
    SENSOR_STATUS_CHECK_INTERVAL: int = int(
        os.getenv("SENSOR_STATUS_CHECK_INTERVAL", "5")
    )  # Check every 5 seconds

    # Database
    DB_NAME: str = os.getenv("DB_NAME", "sensors.db")
    DB_CLEANUP_DAYS: int = int(os.getenv("DB_CLEANUP_DAYS", "30"))  # Keep 30 days of readings
    DB_CLEANUP_HOUR: int = int(os.getenv("DB_CLEANUP_HOUR", "3"))  # Run cleanup at 3 AM

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # Kiosk Modes (time in HH:MM format)
    MORNING_MODE_START: str = os.getenv("MORNING_MODE_START", "05:30")
    DAY_MODE_START: str = os.getenv("DAY_MODE_START", "08:00")
    NIGHT_MODE_START: str = os.getenv("NIGHT_MODE_START", "22:00")


def validate(settings):
    for key in dir(settings):
        if key.endswith(("_INTERVAL", "_TIMEOUT", "_THROTTLE")) or key in (
            "DB_CLEANUP_DAYS",
            "PHOTOS_MAX_EDGE",
        ):
            if getattr(settings, key) < 1:
                raise ValueError(f"{key} must be positive")
    if not 0 <= settings.DB_CLEANUP_HOUR < 24:
        raise ValueError("Invalid database cleanup hour")
    if not settings.PHOTOS_CACHE_DIR:
        raise ValueError("PHOTOS_CACHE_DIR must name a dedicated cache directory")
    if (
        settings.PHOTOS_DIR
        and Path(settings.PHOTOS_DIR).expanduser().resolve()
        == Path(settings.PHOTOS_CACHE_DIR).expanduser().resolve()
    ):
        raise ValueError("PHOTOS_CACHE_DIR must be separate from PHOTOS_DIR")
    if not 1 <= settings.PORT <= 65535 or not 1 <= settings.MQTT_PORT <= 65535:
        raise ValueError("Invalid port")
    times = (settings.MORNING_MODE_START, settings.DAY_MODE_START, settings.NIGHT_MODE_START)
    if (
        not all(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", t) for t in times)
        or not times[0] < times[1] < times[2]
    ):
        raise ValueError("Kiosk start times must be increasing HH:MM values")


config = Config()
validate(config)
