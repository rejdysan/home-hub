import asyncio
import time
from pathlib import Path

from src.calendar_service import GoogleCalendarService
from src.config import config
from src.core.state import state
from src.logger import logger
from src.photo_library import DrivePhotoSource, PhotoLibrary

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def get_calendar_service():
    names, colors = {}, {}
    for key in ("REJDY_ID", "ZUZ_ID", "BANK_HOLIDAYS_CZ", "BANK_HOLIDAYS_SK"):
        field = "GOOGLE_CALENDAR_" + key
        cid = getattr(config, field)
        if cid:
            names[cid] = getattr(config, field.removesuffix("_ID") + "_NAME")
            colors[cid] = getattr(config, field.removesuffix("_ID") + "_COLOR")
    if names:
        return GoogleCalendarService(PROJECT_ROOT / config.GOOGLE_SERVICE_ACCOUNT_FILE, names, colors)
    return None


def _project_path(value: str) -> Path:
    """Expand ~ and resolve relative paths against the project root."""
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def get_photo_library() -> PhotoLibrary:
    """Get or create the photo library (local folder and/or shared Drive folder)."""
    _photo_library = state.library
    if _photo_library is None:
        drive = None
        if config.PHOTOS_DRIVE_FOLDER_ID:
            drive = DrivePhotoSource(
                config.PHOTOS_DRIVE_FOLDER_ID,
                service_account_file=PROJECT_ROOT / config.GOOGLE_SERVICE_ACCOUNT_FILE,
            )
        _photo_library = PhotoLibrary(
            cache_dir=_project_path(config.PHOTOS_CACHE_DIR),
            max_edge=config.PHOTOS_MAX_EDGE,
            local_dir=_project_path(config.PHOTOS_DIR) if config.PHOTOS_DIR else None,
            drive=drive,
        )
    state.library = _photo_library
    return _photo_library


async def update_photo_library() -> None:
    """
    Background task keeping the photo tile's library in sync with its sources.

    Each pass scans the folder / Drive, renders new photos into the cache one
    at a time (they become available as soon as each one is done) and drops
    photos that were removed.
    """
    if not config.PHOTOS_DIR and not config.PHOTOS_DRIVE_FOLDER_ID:
        state.report("photos", "disabled")
        return
    library = get_photo_library()
    logger.info("🖼️ Photo library monitoring started")

    delay = config.PHOTOS_SCAN_INTERVAL
    while True:
        try:
            started = time.monotonic()
            changed = await library.refresh()
            delay = (
                config.PHOTOS_SCAN_INTERVAL
                if changed or library.partial
                else min(max(3600, config.PHOTOS_SCAN_INTERVAL), delay * 2)
            )
            state.report(
                "photos",
                "partial" if library.partial else "ready",
                round((time.monotonic() - started) * 1000),
                delay,
            )
        except Exception as e:
            state.report("photos", "error")
            logger.error(f"⚠️ Photo library error: {e}", exc_info=True)

        await asyncio.sleep(delay)
