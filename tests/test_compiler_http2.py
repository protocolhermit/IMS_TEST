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

import pytest
import aiohttp
from ims_test.compiler.http2_mock import AsyncHTTP2MockServer

@pytest.mark.asyncio
async def test_http2_mock_server_n5_endpoint():
    server = AsyncHTTP2MockServer(host="127.0.0.1", port=0)
    await server.start()
    port = server.site._server.sockets[0].getsockname()[1]

    try:
        async with aiohttp.ClientSession() as session:
            # Test N5 App Session creation
            payload = {"ascReqData": {"afAppId": "ims_voice"}}
            async with session.post(
                f"http://127.0.0.1:{port}/npcf-policyauthorization/v1/app-sessions",
                json=payload
            ) as resp:
                assert resp.status == 201
                data = await resp.json()
                assert "appSessionId" in data
                assert data["appSessionId"] == "sess-12345"
                assert "evSubsc" in data
            assert len(server.received_requests) == 1
            assert server.received_requests[0]["method"] == "POST"
            assert server.received_requests[0]["path"] == "/npcf-policyauthorization/v1/app-sessions"
            assert server.received_requests[0]["body"] == payload
    finally:
        await server.stop()

@pytest.mark.asyncio
async def test_http2_mock_server_nudm_endpoint():
    server = AsyncHTTP2MockServer(host="127.0.0.1", port=0)
    await server.start()
    port = server.site._server.sockets[0].getsockname()[1]

    try:
        async with aiohttp.ClientSession() as session:
            # Test Nudm SDM IMS data retrieval
            supi = "imsi-001010000000001"
            async with session.get(
                f"http://127.0.0.1:{port}/nudm-sdm/v2/{supi}/ims-data"
            ) as resp:
                assert resp.status == 200
                data = await resp.json()
                assert data.get("supi") == supi
                assert "imsProfile" in data
                assert data["imsProfile"].get("regStatus") == "REGISTERED"
    finally:
        await server.stop()

@pytest.mark.asyncio
async def test_http2_mock_server_default_init():
    server = AsyncHTTP2MockServer()
    assert server.host == "127.0.0.1"
    assert server.port == 8080
    assert server.runner is None
    assert server.site is None
    # Stopping without starting should not raise errors
    await server.stop()
