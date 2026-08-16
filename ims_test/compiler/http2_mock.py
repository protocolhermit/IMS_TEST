"""5G Service-Based Architecture (SBA) HTTP/2 Mock Server."""
from __future__ import annotations

import asyncio
from aiohttp import web


class AsyncHTTP2MockServer:
    """Async mock server simulating 5G SBA REST/HTTP endpoints (N5 Policy Auth & Nudm SDM)."""

    def __init__(self, host: str = "127.0.0.1", port: int = 8080):
        self.host = host
        self.port = port
        self.app = web.Application()
        self.runner: web.AppRunner | None = None
        self.site: web.TCPSite | None = None
        self._setup_routes()

    def _setup_routes(self):
        self.app.router.add_post("/npcf-policyauthorization/v1/app-sessions", self._handle_n5_post)
        self.app.router.add_get("/nudm-sdm/v2/{supi}/ims-data", self._handle_nudm_get)

    async def _handle_n5_post(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:
            data = {}
        resp_payload = {
            "appSessionId": "sess-12345",
            "evSubsc": {"events": [{"event": "QOS_TARGET_ACHIEVED"}]},
        }
        return web.json_response(resp_payload, status=201)

    async def _handle_nudm_get(self, request: web.Request) -> web.Response:
        supi = request.match_info.get("supi", "")
        return web.json_response(
            {"supi": supi, "imsProfile": {"regStatus": "REGISTERED"}},
            status=200,
        )

    async def start(self):
        self.runner = web.AppRunner(self.app)
        await self.runner.setup()
        self.site = web.TCPSite(self.runner, self.host, self.port)
        await self.site.start()

    async def stop(self):
        if self.runner:
            await self.runner.cleanup()
            self.runner = None
            self.site = None
