"""Offline regression tests. Use only temporary storage and in-process requests."""

import asyncio
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from fastapi.testclient import TestClient
from PIL import Image
from starlette.websockets import WebSocketDisconnect

import main
from src import database, mqtt_handler, sensor_cache
from src.calendar_service import GoogleCalendarService
from src.config import config, validate
from src.core.schedule import PRAGUE, interval, mode, next_boundary
from src.core.state import State
from src.models import BusStop, OpenMeteoResponse, SensorReading
from src.photo_library import PhotoLibrary
from src.services.feeds import Todoist, departures
from src.services.nhl import _nhl_playoffs_active
from src.services.sensors import Sensors
from src.websocket_manager import Outbox, WebSocketManager


class Storage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "test.db"
        self.enterContext(patch.object(database, "DB_PATH", self.db))
        self.enterContext(patch.object(database, "_connection", None))
        self.addCleanup(database.close_all_connections)
        self.addCleanup(sensor_cache.clear)

    def test_existing_database_and_retention(self):
        with sqlite3.connect(self.db) as db:
            db.execute(
                "CREATE TABLE reading(id INTEGER PRIMARY KEY,sensor TEXT,property TEXT,temp REAL,ts DATETIME)"
            )
            db.executemany(
                "INSERT INTO reading(sensor,property,temp,ts) VALUES('room','temperature',1,'2000-01-01')",
                [()] * 2001,
            )
        db.close()
        database.init_db()
        database.init_db()
        database.save_readings(
            [SensorReading("room", "temperature", 0, datetime.now(timezone.utc).isoformat())]
        )
        self.assertEqual(database.cleanup_old_readings(30), 2001)
        self.assertEqual(database.cleanup_old_readings(30), 0)
        self.assertTrue(database.database_ready())
        with database.get_db_connection() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM reading").fetchone()[0], 1)
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        self.assertEqual(database.get_current_status()[0].temp, 0)
        self.assertGreater(database.get_database_stats()["bytes"], 0)
        with self.assertRaises(ValueError):
            database.cleanup_old_readings(0)

    def test_lifespan_without_network(self):
        mqtt = Mock()

        async def idle(*args):
            await asyncio.Event().wait()

        for name in ("update_nhl_data", "monitor_system", "cleanup", "update_photo_library"):
            self.enterContext(patch.object(main, name, idle))
        self.enterContext(patch.object(main.feeds, "jobs", return_value=[]))
        self.enterContext(patch.object(mqtt_handler, "setup_mqtt", return_value=mqtt))
        with client() as c:
            self.assertEqual(c.get("/").status_code, 200)
            self.assertTrue(database.database_ready())
            mqtt_handler._sensor_callback("balcony", "temperature", 0)
            self.assertEqual(c.get("/health").status_code, 503)
        self.assertIsNone(mqtt_handler._sensor_callback)
        self.assertEqual(database.get_current_status()[0].temp, 0)
        mqtt.loop_stop.assert_called_once()


class Streams(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        sensor_cache.clear()
        self.addCleanup(sensor_cache.clear)
        self.enterContext(patch.object(mqtt_handler, "sensor_last_seen", {}))
        self.enterContext(patch.object(mqtt_handler, "sensor_monotonic", {}))

    async def test_old_firmware_and_expiry(self):
        callback = Mock()
        with patch.object(mqtt_handler, "_sensor_callback", callback):
            for value in (b"0.00C", b"nan", b"800", b"inf", b"bad", b"x" * 65):
                mqtt_handler.on_message(
                    None, None, SimpleNamespace(topic="pico/temperature/Balcony", payload=value)
                )
        callback.assert_called_once_with("balcony", "temperature", 0)
        self.assertTrue(mqtt_handler.get_sensor_status()["balcony"].online)
        mqtt_handler.sensor_monotonic["balcony"] -= config.SENSOR_OFFLINE_TIMEOUT + 1
        self.assertFalse(mqtt_handler.get_sensor_status()["balcony"].online)

    async def test_delta_and_throttle(self):
        sensors = Sensors()
        with (
            patch("src.services.sensors.manager.publish") as send,
            patch.object(database, "save_readings") as save,
        ):
            for n in (10, 12, 12):
                sensors.accept("balcony", "temperature", n)
            sensors.accept("balcony", "humidity", 50)
            await sensors.finish()
            save.assert_called_once()
            self.assertEqual(len(save.call_args.args[0]), 2)
            self.assertEqual(len(send.call_args.args[1]), 2)
            send.reset_mock()
            sensors.accept("balcony", "temperature", 12)
            await sensors.finish()
            send.assert_not_called()
            sensors.accept("balcony", "temperature", 13)
            await sensors.finish()
            save.assert_called_once()
            self.assertEqual(send.call_args.args[1][0]["temp"], 13)

    async def test_failed_write_retries_latest_value(self):
        sensors = Sensors()
        with (
            patch("src.services.sensors.state", State()) as state,
            patch("src.services.sensors.logger"),
            patch.object(database, "save_readings", side_effect=[OSError(), None]) as save,
        ):
            sensors.accept("bedroom", "temperature", 19)
            await sensors.finish()
            self.assertFalse(state.storage_ok)
            sensors.accept("bedroom", "temperature", 20)
            await sensors.finish()
            self.assertTrue(state.storage_ok)
            self.assertEqual(save.call_args.args[0][0].temp, 20)
            self.assertFalse(sensors.pending)

    async def test_slow_client_coalesces_by_property_and_topic(self):
        mgr = WebSocketManager()
        slow = Outbox()
        fast = Outbox()
        mgr.clients = {1: slow, 2: fast}
        for n in range(10):
            mgr.publish("sensors", [dict(sensor="room", prop="temperature", temp=n)])
            mgr.publish("weather", dict(temp=n))
            for _ in range(2):
                await fast.next()
        mgr.publish("sensors", [dict(sensor="room", prop="humidity", temp=45)])
        self.assertEqual(len(slow.pending), 2)
        self.assertEqual([x["temp"] for x in json.loads(await slow.next())["data"]], [9, 45])
        self.assertEqual(json.loads(await slow.next())["data"]["temp"], 9)

    async def test_photos_retry_and_prune_independently(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / "album"
            directory.mkdir()
            file = directory / "good.jpg"
            Image.new("RGB", (300, 200)).save(file)
            library = PhotoLibrary(Path(root) / "cache", 160, local_dir=directory)
            self.assertTrue(await library.refresh())
            photo = library.next_photo()
            self.assertTrue(library.file_path(photo.id + ".jpg"))
            self.assertIsNone(library.file_path("../good.jpg"))
            with patch.object(library, "_save_manifest") as save:
                self.assertFalse(await library.refresh())
                save.assert_not_called()
            with patch("src.photo_library.scan_local", side_effect=OSError()):
                await library.refresh()
                self.assertEqual(library.ready_count, 1)
            file.rename(directory / "new.jpg")
            with patch("src.photo_library.render_photo", side_effect=OSError()):
                await library.refresh()
                self.assertTrue(library.partial)
                self.assertEqual(library.ready_count, 0)
            await library.refresh()
            self.assertEqual(library.ready_count, 0)
            library._failed = {key: (1, 0) for key in library._failed}
            await library.refresh()
            self.assertEqual(library.ready_count, 1)

    async def test_todoist_pagination_cache_and_partial_outage(self):
        calls = []
        broken = False

        def handler(req):
            if "/projects/" in req.url.path:
                calls.append(req.url.path)
                return httpx.Response(200, json={"name": "Test"})
            project = req.url.params["project_id"]
            if broken and project == "two":
                return httpx.Response(503)
            if "cursor" in req.url.params:
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {"content": "B", "child_order": 2},
                            {"content": "done", "checked": True},
                        ]
                    },
                )
            return httpx.Response(
                200, json={"results": [{"content": "A", "child_order": 1}], "next_cursor": "page2"}
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            service = Todoist(http)
            service.ids = ["one", "two"]
            result, partial = await service.fetch()
            self.assertFalse(partial)
            broken = True
            result, partial = await service.fetch()
            self.assertTrue(partial)
            self.assertEqual(result["failed"], ["two"])
            self.assertEqual([t["content"] for t in result["projects"][1]["tasks"]], ["A", "B"])
            self.assertEqual(len(calls), 2)


def client(origin="http://localhost:8000", peer="127.0.0.1"):
    return TestClient(main.app, base_url=origin, client=(peer, 50000))


class Integration(unittest.TestCase):
    def test_local_routes_and_socket(self):
        c = client()
        response = c.get("/api/config")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("password", response.text.lower())
        self.assertEqual(c.get("/api/config", headers={"origin": "http://elsewhere"}).status_code, 403)
        self.assertEqual(c.get("/api/config", headers={"host": "localhost:invalid"}).status_code, 403)
        with c.websocket_connect(
            "ws://localhost:8000/ws", headers={"origin": "http://localhost:8000"}
        ) as ws:
            self.assertEqual(ws.receive_json()["type"], "initial")
        with (
            self.assertRaises(WebSocketDisconnect),
            c.websocket_connect("ws://localhost:8000/ws", headers={"origin": "https://elsewhere"}),
        ):
            self.fail("Unexpected connection")

    def test_remote_requires_auth_and_origin(self):
        host = "https://kiosk.example"
        with patch.multiple(
            config, ALLOWED_ORIGINS={host}, DASHBOARD_USER="tester", DASHBOARD_PASSWORD="fixture"
        ):
            c = client(host, "192.0.2.1")
            self.assertEqual(c.get("/").status_code, 401)
            self.assertEqual(c.get("/", auth=("tester", "fixture")).status_code, 200)
            self.assertEqual(client(host, "127.0.0.1").get("/").status_code, 401)
            self.assertEqual(client(peer="192.0.2.1").get("/").status_code, 403)

    def test_schedule_and_dst(self):
        with patch.multiple(
            config, MORNING_MODE_START="05:30", DAY_MODE_START="08:00", NIGHT_MODE_START="22:00"
        ):
            self.assertEqual(
                [mode(datetime(2026, 1, 1, h, m)) for h, m in [(5, 29), (5, 30), (8, 0), (22, 0)]],
                ["night", "morning", "day", "night"],
            )
            before = datetime(2026, 3, 28, 23, tzinfo=PRAGUE)
            self.assertEqual(next_boundary(before).timestamp() - before.timestamp(), 5.5 * 3600)
            self.assertIsNone(interval("transport", "night", 20))
            self.assertEqual(interval("transport", "day", 20), 45)
            with patch.object(config, "DAY_MODE_START", "05:30"), self.assertRaises(ValueError):
                validate(config)

    def test_departures(self):
        item = {"route": {"short_name": "146"}, "stop": {"id": BusStop.MALESICKA.value}, "trip": {}}
        data = departures(
            {
                "departures": [
                    item,
                    {**item, "trip": {"is_canceled": True}},
                    {**item, "departure_timestamp": {"minutes": "<1"}},
                    {**item, "departure_timestamp": {"predicted": "2026-03-29T01:15Z"}},
                ]
            }
        )
        self.assertEqual(len(data["malesicka"]), 3)
        self.assertIsNone(data["malesicka"][-1]["mins"])
        self.assertIn("03:15:00", [i["time_predicted"] for i in data["malesicka"]])
        with self.assertRaises(ValueError):
            OpenMeteoResponse.from_dict({})

    def test_calendar_pagination_and_partial(self):
        service = GoogleCalendarService(Path("unused.json"), {"a": "Family", "b": "Friends"})
        service.service = Mock()
        api = service.service.events.return_value.list
        event = {
            "summary": "Birthday",
            "id": "one",
            "start": {"date": "2026-01-01"},
            "end": {"date": "2026-01-02"},
        }
        api.return_value.execute.side_effect = [
            {"items": [event], "nextPageToken": "two"},
            {"items": [{"status": "cancelled"}]},
            OSError(),
        ]
        snapshot = service.fetch_events()
        self.assertEqual(len(snapshot.events), 1)
        self.assertTrue(snapshot.events[0].all_day)
        self.assertTrue(service.partial)
        self.assertEqual(api.call_args_list[1].kwargs["pageToken"], "two")
        params = api.call_args.kwargs
        self.assertEqual(
            (
                datetime.fromisoformat(params["timeMax"]).date()
                - datetime.fromisoformat(params["timeMin"]).date()
            ).days,
            42,
        )

    def test_projected_bracket_is_not_playoffs(self):
        team = SimpleNamespace(wins=0)
        bracket = SimpleNamespace(stage=1, series=[SimpleNamespace(top=team, bottom=None)])
        self.assertFalse(_nhl_playoffs_active(bracket, [], []))
        team.wins = 1
        self.assertTrue(_nhl_playoffs_active(bracket, [], []))
