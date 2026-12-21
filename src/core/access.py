"""Default to loopback. Opt in to remote clients with an explicit origin and credentials."""

import base64
import re
import secrets

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import Response

from src.config import config


class Access:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        kind = scope["type"]
        if kind not in {"http", "websocket"}:
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        host = headers.get("host", "").lower()
        scheme = {"ws": "http", "wss": "https"}.get(scope["scheme"], scope["scheme"])
        expected = f"{scheme}://{host}"
        peer = (scope.get("client") or ("",))[0]
        loopback = peer in {"::1", "127.0.0.1"}
        local = loopback and bool(
            re.fullmatch(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]{1,5})?", host)
        )
        # A local TLS proxy must preserve the public Host and forward Authorization.
        if loopback and not local and f"https://{host}" in config.ALLOWED_ORIGINS:
            expected = f"https://{host}"
        allowed = local or expected in config.ALLOWED_ORIGINS
        if origin is not None or kind == "websocket":
            allowed &= origin == expected
        credentials = base64.b64encode(f"{config.DASHBOARD_USER}:{config.DASHBOARD_PASSWORD}".encode())
        authenticated = local or (
            config.DASHBOARD_PASSWORD
            and secrets.compare_digest(
                headers.get("authorization", "").encode(), b"Basic " + credentials
            )
        )
        if not allowed or not authenticated:
            if kind == "websocket":
                return await send({"type": "websocket.close", "code": 1008})
            return await Response(
                status_code=401 if allowed else 403,
                headers={"WWW-Authenticate": 'Basic realm="Home Hub"'} if allowed else {},
            )(scope, receive, send)

        async def secure(message):
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                out.setdefault("cache-control", "no-store")
                out["x-content-type-options"] = "nosniff"
                out["referrer-policy"] = "no-referrer"
                out["content-security-policy"] = (
                    "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; "
                    "style-src 'self' 'unsafe-inline'; img-src 'self' https://assets.nhle.com; "
                    "connect-src 'self' " + expected.replace("http", "ws", 1)
                )
            await send(message)

        await self.app(scope, receive, secure)
