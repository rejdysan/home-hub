"""HTTP and WebSocket entry points. Jobs run in the application lifespan."""

import asyncio
import time
from pathlib import Path

from fastapi import APIRouter, WebSocket
from fastapi.responses import FileResponse, JSONResponse, Response

from src import mqtt_handler, system_info
from src.config import config
from src.core.schedule import mode
from src.core.state import state
from src.services.library import get_photo_library
from src.websocket_manager import manager

router = APIRouter()
STATIC = Path(__file__).parent / "static"


@router.get("/")
async def dashboard():
    return FileResponse(STATIC / "index.html")


@router.get("/diagnostics")
async def diagnostics_page():
    return FileResponse(STATIC / "diagnostics.html")


@router.get("/health")
async def health_check():
    checks = await asyncio.to_thread(system_info.health)
    ok = checks["mqtt"] and checks["database"]
    return JSONResponse(
        {
            "status": "healthy" if ok else "degraded",
            "checks": {k: "up" if v else "down" for k, v in checks.items()},
            "websocket_connections": len(manager.clients),
        },
        status_code=200 if ok else 503,
    )


@router.get("/api/config")
async def frontend_config():
    return {
        "morning_mode_start": config.MORNING_MODE_START,
        "day_mode_start": config.DAY_MODE_START,
        "night_mode_start": config.NIGHT_MODE_START,
        "nhl_tile_rotate_interval": config.NHL_TILE_ROTATE_INTERVAL * 1000,
        "photos_tile_rotate_interval": config.PHOTOS_TILE_ROTATE_INTERVAL * 1000,
    }


@router.get("/api/diagnostics")
async def diagnostics():
    result = await asyncio.to_thread(system_info.diagnostics)
    library = get_photo_library()
    return {
        **result,
        "mode": mode(),
        "uptime": int(time.time() - state.started),
        "history": list(state.history),
        "feeds": state.feeds,
        "errors": list(state.errors),
        "health": state.data.get("health", {}),
        "sensors": {name: s.to_dict() for name, s in mqtt_handler.get_sensor_status().items()},
        "photos": {
            "ready": library.ready_count,
            "pending": library.pending_count,
            "bytes": library.cache_bytes,
        },
        "cleanup": state.last_cleanup,
        "clients": len(manager.clients),
    }


@router.get("/api/photos/next")
async def next_photo():
    library = get_photo_library()
    photo = library.next_photo()
    return {
        "photo": {
            **photo.to_dict(),
            "url": f"/photos/{photo.id}.jpg",
            "backdrop": f"/photos/{photo.id}.blur.jpg",
        }
        if photo
        else None,
        "loaded": library.loaded or (not config.PHOTOS_DIR and not config.PHOTOS_DRIVE_FOLDER_ID),
        "ready": library.ready_count,
        "pending": library.pending_count,
    }


@router.get("/photos/{name}")
async def photo_file(name: str):
    path = get_photo_library().file_path(name)
    if not path:
        return Response(status_code=404)
    return FileResponse(
        path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400, immutable"}
    )


@router.websocket("/ws")
async def updates(websocket: WebSocket):
    await manager.serve(websocket, state.snapshot)
