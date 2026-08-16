"""SUT socket health probe."""
import asyncio


async def probe_socket(host: str, port: int, timeout: float = 1.0) -> bool:
    """Probe if a TCP socket is listening at host:port within timeout seconds."""
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=timeout
        )
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:
        return False
