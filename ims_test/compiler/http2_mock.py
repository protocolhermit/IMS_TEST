# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Protocol Hermit <protocolhermit@gmail.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""5G Service-Based Architecture (SBA) REST Mock Server (HTTP/1.1 via aiohttp)."""
from __future__ import annotations

from typing import Any
from aiohttp import web


class AsyncHTTP2MockServer:
    """Async mock server simulating 5G SBA REST endpoints (N5 Policy Auth & Nudm SDM).

    Note: Served over HTTP/1.1 using aiohttp.web (not wire HTTP/2 / h2c).
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 8080):
        self.host = host
        self.port = port
        self.app = web.Application()
        self.runner: web.AppRunner | None = None
        self.site: web.TCPSite | None = None
        self.received_requests: list[dict[str, Any]] = []
        self._setup_routes()

    def _setup_routes(self):
        self.app.router.add_post("/npcf-policyauthorization/v1/app-sessions", self._handle_n5_post)
        self.app.router.add_get("/nudm-sdm/v2/{supi}/ims-data", self._handle_nudm_get)

    async def _handle_n5_post(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:
            data = {}
        self.received_requests.append({
            "method": request.method,
            "path": request.path,
            "body": data,
        })
        resp_payload = {
            "appSessionId": "sess-12345",
            "evSubsc": {"events": [{"event": "QOS_TARGET_ACHIEVED"}]},
        }
        return web.json_response(resp_payload, status=201)

    async def _handle_nudm_get(self, request: web.Request) -> web.Response:
        supi = request.match_info.get("supi", "")
        self.received_requests.append({
            "method": request.method,
            "path": request.path,
            "supi": supi,
        })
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
