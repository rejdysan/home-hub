"""Each client has one sender and one pending update per topic."""

import asyncio
import json
from contextlib import suppress

from anyio import CancelScope
from starlette.websockets import WebSocketDisconnect


class Outbox:
    def __init__(self):
        self.pending = {}
        self.ready = asyncio.Event()

    def put(self, topic, payload):
        if topic == "sensors":
            delta = self.pending.setdefault(topic, {})
            for item in payload:
                delta[item["sensor"], item["prop"]] = item
        else:
            self.pending[topic] = payload
        self.ready.set()

    async def next(self):
        try:
            await asyncio.wait_for(self.ready.wait(), 30)
        except TimeoutError:
            return '{"type":"heartbeat"}'
        topic = next(iter(self.pending))
        payload = self.pending.pop(topic)
        if not self.pending:
            self.ready.clear()
        if topic == "sensors":
            return json.dumps({"type": topic, "data": list(payload.values())}, allow_nan=False)
        return payload


class WebSocketManager:
    MAX_CONNECTIONS = 10

    def __init__(self):
        self.clients = {}

    def publish(self, topic, data):
        if not self.clients:
            return
        payload = (
            data
            if topic == "sensors"
            else json.dumps({"type": topic, "data": data}, allow_nan=False, separators=(",", ":"))
        )
        for queue in self.clients.values():
            queue.put(topic, payload)

    async def serve(self, ws, snapshot):
        if len(self.clients) >= self.MAX_CONNECTIONS:
            await ws.close(code=1008)
            return
        queue = self.clients[ws] = Outbox()
        tasks = []
        try:
            await ws.accept()
            # Capture state and clear pre-snapshot updates without yielding.
            queue.pending.clear()
            queue.ready.clear()
            initial = snapshot()
            await asyncio.wait_for(ws.send_json(initial), 5)

            async def send():
                while True:
                    message = await queue.next()
                    await asyncio.wait_for(ws.send_text(message), 5)

            async def receive():
                while True:
                    await ws.receive_text()

            tasks = [asyncio.create_task(send()), asyncio.create_task(receive())]
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (WebSocketDisconnect, TimeoutError, OSError):
            pass
        finally:
            self.clients.pop(ws, None)
            for task in tasks:
                task.cancel()
            # Finish sender cleanup even if the ASGI request scope is cancelled.
            with CancelScope(shield=True):
                await asyncio.gather(*tasks, return_exceptions=True)
                with suppress(RuntimeError, OSError, TimeoutError, WebSocketDisconnect):
                    await asyncio.wait_for(ws.close(), 1)


manager = WebSocketManager()
