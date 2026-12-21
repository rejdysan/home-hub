"""Home Hub runs one MQTT consumer and one shared dashboard snapshot."""

import asyncio
from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src import database, mqtt_handler, sensor_cache
from src.config import config
from src.core.access import Access
from src.logger import logger
from src.routes import STATIC, router
from src.services import feeds
from src.services.library import update_photo_library
from src.services.nhl import update_nhl_data
from src.services.sensors import Sensors, cleanup
from src.system_info import monitor_system


@asynccontextmanager
async def lifespan(app):
    loop = asyncio.get_running_loop()
    sensors = Sensors()
    mqtt = mqtt_handler.setup_mqtt()
    tasks = []
    async with httpx.AsyncClient(
        timeout=10, limits=httpx.Limits(max_connections=12, max_keepalive_connections=6)
    ) as client:
        try:
            database.init_db()
            sensor_cache.clear()
            sensor_cache.load_from_db()
            mqtt_handler.set_sensor_callback(
                lambda *sample: loop.call_soon_threadsafe(sensors.accept, *sample)
            )
            # Keep the clock and cached values available during broker outages.
            mqtt.connect_async(config.MQTT_BROKER, config.MQTT_PORT, keepalive=config.MQTT_KEEPALIVE)
            mqtt.loop_start()
            workers = [
                monitor_system(),
                sensors.monitor(),
                cleanup(),
                update_photo_library(),
                update_nhl_data(client),
                *feeds.jobs(client),
            ]
            tasks = [asyncio.create_task(job) for job in workers]
            logger.info("Home Hub started")
            yield
        finally:
            mqtt_handler.set_sensor_callback(None)
            mqtt.disconnect()
            await asyncio.to_thread(mqtt.loop_stop)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await sensors.finish()
            await asyncio.to_thread(database.close_all_connections)


app = FastAPI(title="Home Hub", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(Access)
app.include_router(router)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

if __name__ == "__main__":
    uvicorn.run(
        app,
        host=config.HOST,
        port=config.PORT,
        log_level=config.LOG_LEVEL.lower(),
        access_log=False,
        proxy_headers=False,
        ws_max_size=4096,
    )
