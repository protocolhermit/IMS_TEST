import pytest
import aiohttp
from ims_test.compiler.http2_mock import AsyncHTTP2MockServer

@pytest.mark.asyncio
async def test_http2_mock_server_n5_endpoint():
    server = AsyncHTTP2MockServer(host="127.0.0.1", port=18080)
    await server.start()
    
    try:
        async with aiohttp.ClientSession() as session:
            # Test N5 App Session creation
            payload = {"ascReqData": {"afAppId": "ims_voice"}}
            async with session.post(
                "http://127.0.0.1:18080/npcf-policyauthorization/v1/app-sessions",
                json=payload
            ) as resp:
                assert resp.status == 201
                data = await resp.json()
                assert "appSessionId" in data
                assert data["appSessionId"] == "sess-12345"
                assert "evSubsc" in data
    finally:
        await server.stop()

@pytest.mark.asyncio
async def test_http2_mock_server_nudm_endpoint():
    server = AsyncHTTP2MockServer(host="127.0.0.1", port=18081)
    await server.start()
    
    try:
        async with aiohttp.ClientSession() as session:
            # Test Nudm SDM IMS data retrieval
            supi = "imsi-001010000000001"
            async with session.get(
                f"http://127.0.0.1:18081/nudm-sdm/v2/{supi}/ims-data"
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
